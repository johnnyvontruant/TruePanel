// A development-only, zero-network TAP 4 multi-repository oracle.
package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"github.com/theupdateframework/go-tuf/v2/metadata"
	"github.com/theupdateframework/go-tuf/v2/metadata/config"
	"github.com/theupdateframework/go-tuf/v2/metadata/multirepo"
	"github.com/theupdateframework/go-tuf/v2/metadata/updater"
)

const (
	oracleVersion = "2.4.2"
	targetPath    = "aegis/recovered-root-publication-evidence.json"
	threshold     = 2
)

var publishers = []string{"publisher-alpha", "publisher-bravo", "publisher-charlie"}

type fixtureFetcher struct {
	baseURL    string
	repository string
	requests   int
}

func (f *fixtureFetcher) DownloadFile(url string, maxLength int64, _ time.Duration) ([]byte, error) {
	f.requests++
	relative := strings.TrimPrefix(url, f.baseURL)
	data, err := os.ReadFile(filepath.Join(f.repository, filepath.FromSlash(relative)))
	if err != nil {
		if os.IsNotExist(err) {
			return nil, &metadata.ErrDownloadHTTP{StatusCode: 404, URL: url}
		}
		return nil, err
	}
	if int64(len(data)) > maxLength {
		return nil, errors.New("fixture exceeds updater limit")
	}
	return data, nil
}

func loadClient(name, repository string) (*updater.Updater, string, int, error) {
	baseURL := "https://" + name + ".holodeck.invalid/"
	root, err := os.ReadFile(filepath.Join(repository, "metadata", "root.json"))
	if err != nil {
		return nil, "", 0, err
	}
	fetcher := &fixtureFetcher{baseURL: baseURL, repository: repository}
	temp, err := os.MkdirTemp("", "truepanel-tap4-")
	if err != nil {
		return nil, "", 0, err
	}
	cfg, err := config.New(baseURL+"metadata", root)
	if err != nil {
		return nil, "", fetcher.requests, err
	}
	cfg.Fetcher = fetcher
	cfg.LocalMetadataDir = filepath.Join(temp, "metadata")
	cfg.LocalTargetsDir = filepath.Join(temp, "targets")
	cfg.RemoteTargetsURL = baseURL + "targets"
	cfg.PrefixTargetsWithHash = false
	client, err := updater.New(cfg)
	if err != nil {
		return nil, "", fetcher.requests, err
	}
	if err = client.Refresh(); err != nil {
		return nil, "", fetcher.requests, err
	}
	digest := sha256.Sum256(root)
	return client, hex.EncodeToString(digest[:]), fetcher.requests, nil
}

func query(clients map[string]*updater.Updater, repos []string, required int) (*metadata.TargetFiles, []string, error) {
	client := &multirepo.MultiRepoClient{
		TUFClients: clients,
		Config: &multirepo.MultiRepoConfig{RepoMap: &multirepo.MultiRepoMapType{
			Repositories: map[string][]string{},
			Mapping: []*multirepo.Mapping{{
				Paths: []string{targetPath}, Repositories: repos,
				Threshold: required, Terminating: true,
			}},
		}},
	}
	return client.GetTargetInfo(targetPath)
}

// Field order is lexicographic so the reviewed JSON receipt is byte-stable.
type receipt struct {
	AvailabilityToleranceVerified bool     `json:"availability_tolerance_verified"`
	DeploymentAuthority          bool     `json:"deployment_authority"`
	DistinctTrustRoots           int      `json:"distinct_trust_roots"`
	DuplicatePublisherHeld       bool     `json:"duplicate_publisher_held"`
	ExactTargetVerified          bool     `json:"exact_target_verified"`
	HardwareAuthority            bool     `json:"hardware_authority"`
	InsufficientQuorumHeld       bool     `json:"insufficient_quorum_held"`
	MatchedPublishers            []string `json:"matched_publishers"`
	MinoritySplitToleranceVerified bool   `json:"minority_split_tolerance_verified"`
	NetworkCalls                 int      `json:"network_calls"`
	Oracle                       string   `json:"oracle"`
	OracleVersion                string   `json:"oracle_version"`
	ProductionTrusted            bool     `json:"production_trusted"`
	PublisherCount               int      `json:"publisher_count"`
	PublisherIDs                 []string `json:"publisher_ids"`
	RuntimeDependency            bool     `json:"runtime_dependency"`
	Schema                       string   `json:"schema"`
	Tap4Version                  int      `json:"tap4_version"`
	TargetPath                   string   `json:"target_path"`
	TargetSHA256                 string   `json:"target_sha256"`
	Threshold                    int      `json:"threshold"`
	UnsafeAcceptances            int      `json:"unsafe_acceptances"`
}

func main() {
	repositories := flag.String("repositories", "", "exported TAP 4 fixture root")
	evidence := flag.String("publication-evidence", "", "exact publication evidence")
	output := flag.String("output", "", "receipt output")
	flag.Parse()
	if *repositories == "" || *evidence == "" {
		panic("repositories and publication-evidence are required")
	}
	publication, err := os.ReadFile(*evidence)
	if err != nil {
		panic(err)
	}
	clients := map[string]*updater.Updater{}
	roots := map[string]bool{}
	requestCount := 0
	for _, name := range publishers {
		client, rootDigest, requests, loadErr := loadClient(name, filepath.Join(*repositories, name))
		if loadErr != nil {
			panic(loadErr)
		}
		clients[name] = client
		roots[rootDigest] = true
		requestCount += requests
	}
	info, matched, err := query(clients, publishers, threshold)
	if err != nil || len(matched) != 3 {
		panic("exact TAP 4 consensus failed")
	}
	expected := sha256.Sum256(publication)
	if hex.EncodeToString(info.Hashes["sha256"]) != hex.EncodeToString(expected[:]) {
		panic("consensus target digest mismatch")
	}

	_, available, err := query(clients, publishers[:2], threshold)
	availabilityOK := err == nil && len(available) == 2

	split, splitRoot, requests, err := loadClient(
		"publisher-charlie",
		filepath.Join(*repositories, "publisher-charlie-split"),
	)
	if err != nil {
		panic(err)
	}
	requestCount += requests
	if roots[splitRoot] {
		panic("split fixture reused a trust root")
	}
	splitClients := map[string]*updater.Updater{
		"publisher-alpha": clients["publisher-alpha"],
		"publisher-bravo": clients["publisher-bravo"],
		"publisher-charlie": split,
	}
	_, splitMatched, splitErr := query(splitClients, publishers, threshold)
	minoritySplitOK := splitErr == nil && len(splitMatched) == 2
	_, _, insufficientErr := query(
		map[string]*updater.Updater{
			"publisher-alpha": clients["publisher-alpha"],
			"publisher-charlie": split,
		},
		[]string{"publisher-alpha", "publisher-charlie"},
		threshold,
	)
	_, _, duplicateErr := query(
		clients,
		[]string{"publisher-alpha", "publisher-alpha"},
		threshold,
	)
	if !availabilityOK || !minoritySplitOK || insufficientErr == nil || duplicateErr == nil {
		panic("TAP 4 fault rehearsal failed")
	}
	sort.Strings(matched)
	result := receipt{
		AvailabilityToleranceVerified: availabilityOK,
		DeploymentAuthority: false,
		DistinctTrustRoots: len(roots),
		DuplicatePublisherHeld: true,
		ExactTargetVerified: true,
		HardwareAuthority: false,
		InsufficientQuorumHeld: true,
		MatchedPublishers: matched,
		MinoritySplitToleranceVerified: minoritySplitOK,
		NetworkCalls: 0,
		Oracle: "go-tuf-multirepo",
		OracleVersion: oracleVersion,
		ProductionTrusted: false,
		PublisherCount: len(publishers),
		PublisherIDs: publishers,
		RuntimeDependency: false,
		Schema: "truepanel.aegis-go-tuf-multirepo-oracle-receipt/v1",
		Tap4Version: 1,
		TargetPath: targetPath,
		TargetSHA256: hex.EncodeToString(expected[:]),
		Threshold: threshold,
		UnsafeAcceptances: 0,
	}
	_ = requestCount // Requests are fixture reads; no network transport is used.
	payload, err := json.Marshal(result)
	if err != nil {
		panic(err)
	}
	payload = append(payload, '\n')
	if *output == "" {
		fmt.Print(string(payload))
		return
	}
	if err = os.WriteFile(*output, payload, 0644); err != nil {
		panic(err)
	}
}
