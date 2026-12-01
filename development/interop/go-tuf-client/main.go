// A development-only, offline go-tuf oracle for the AEGIS TUF fixture.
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
	"github.com/theupdateframework/go-tuf/v2/metadata/updater"
)

const (
	oracleVersion = "2.4.2"
	targetPath    = "aegis/recovered-root-publication-evidence.json"
	baseURL       = "https://holodeck.invalid/"
)

type fixtureFetcher struct {
	repository string
	overrides  map[string][]byte
	missing    map[string]bool
	requests   []string
}

func (f *fixtureFetcher) DownloadFile(url string, maxLength int64, _ time.Duration) ([]byte, error) {
	f.requests = append(f.requests, url)
	relative := strings.TrimPrefix(url, baseURL)
	if f.missing[relative] {
		return nil, &metadata.ErrDownloadHTTP{StatusCode: 404, URL: url}
	}
	data, ok := f.overrides[relative]
	if !ok {
		var err error
		data, err = os.ReadFile(filepath.Join(f.repository, filepath.FromSlash(relative)))
		if err != nil {
			if os.IsNotExist(err) {
				return nil, &metadata.ErrDownloadHTTP{StatusCode: 404, URL: url}
			}
			return nil, err
		}
	}
	if int64(len(data)) > maxLength {
		return nil, errors.New("fixture exceeds updater limit")
	}
	return data, nil
}

func runClient(repository string, bootstrap []byte, overrides map[string][]byte, missing map[string]bool) ([]byte, int, error) {
	fetcher := &fixtureFetcher{repository: repository, overrides: overrides, missing: missing}
	temp, err := os.MkdirTemp("", "truepanel-go-tuf-")
	if err != nil { return nil, 0, err }
	defer os.RemoveAll(temp)
	cfg, err := config.New(baseURL+"metadata", bootstrap)
	if err != nil { return nil, len(fetcher.requests), err }
	cfg.Fetcher = fetcher
	cfg.LocalMetadataDir = filepath.Join(temp, "metadata")
	cfg.LocalTargetsDir = filepath.Join(temp, "targets")
	cfg.RemoteTargetsURL = baseURL + "targets"
	cfg.PrefixTargetsWithHash = false
	client, err := updater.New(cfg)
	if err != nil { return nil, len(fetcher.requests), err }
	if err = client.Refresh(); err != nil { return nil, len(fetcher.requests), err }
	info, err := client.GetTargetInfo(targetPath)
	if err != nil { return nil, len(fetcher.requests), err }
	if info == nil { return nil, len(fetcher.requests), errors.New("target not found") }
	_, data, err := client.DownloadTarget(info, "", "")
	return data, len(fetcher.requests), err
}

// Keep fields in lexicographic JSON-key order so reviewed receipts are byte-stable
// across the Go and Python evidence pipelines.
type receipt struct {
	BootstrapVerified bool `json:"bootstrap_verified"`
	DeploymentAuthority bool `json:"deployment_authority"`
	ExactTargetBytesVerified bool `json:"exact_target_bytes_verified"`
	HardwareAuthority bool `json:"hardware_authority"`
	HeldFaults []string `json:"held_faults"`
	NegativeScenarios int `json:"negative_scenarios"`
	NetworkCalls int `json:"network_calls"`
	Oracle string `json:"oracle"`
	OracleVersion string `json:"oracle_version"`
	PositiveScenarios int `json:"positive_scenarios"`
	ProductionTrusted bool `json:"production_trusted"`
	RefreshVerified bool `json:"refresh_verified"`
	RequestCount int `json:"request_count"`
	RuntimeDependency bool `json:"runtime_dependency"`
	Schema string `json:"schema"`
	TargetPath string `json:"target_path"`
	TargetSHA256 string `json:"target_sha256"`
	UnsafeAcceptances int `json:"unsafe_acceptances"`
}

func main() {
	repository := flag.String("repository", "", "exported offline TUF repository")
	evidence := flag.String("publication-evidence", "", "exact publication evidence")
	output := flag.String("output", "", "receipt output")
	flag.Parse()
	if *repository == "" || *evidence == "" { panic("repository and publication-evidence are required") }
	publication, err := os.ReadFile(*evidence); if err != nil { panic(err) }
	root, err := os.ReadFile(filepath.Join(*repository, "metadata", "root.json")); if err != nil { panic(err) }
	downloaded, requestCount, err := runClient(*repository, root, nil, nil)
	if err != nil || string(downloaded) != string(publication) { panic("exact target recovery failed") }

	faults := map[string]func() error{
		"target-substitution": func() error { _, _, e := runClient(*repository, root, map[string][]byte{"targets/"+targetPath: []byte("substituted")}, nil); return e },
		"missing-target": func() error { _, _, e := runClient(*repository, root, nil, map[string]bool{"targets/"+targetPath: true}); return e },
		"snapshot-substitution": func() error { _, _, e := runClient(*repository, root, map[string][]byte{"metadata/snapshot.json": []byte("{}")}, nil); return e },
		"wrong-bootstrap": func() error { _, _, e := runClient(*repository, []byte("{}"), nil, nil); return e },
	}
	held := make([]string, 0, len(faults))
	for name, scenario := range faults { if scenario() == nil { panic("unsafe oracle acceptance: "+name) }; held = append(held, name) }
	sort.Strings(held)
	digest := sha256.Sum256(publication)
	result := receipt{
		Schema:"truepanel.aegis-go-tuf-client-oracle-receipt/v1", Oracle:"go-tuf", OracleVersion:oracleVersion,
		TargetPath:targetPath, TargetSHA256:hex.EncodeToString(digest[:]), BootstrapVerified:true, RefreshVerified:true,
		ExactTargetBytesVerified:true, PositiveScenarios:1, NegativeScenarios:len(held), HeldFaults:held,
		UnsafeAcceptances:0, NetworkCalls:0, RuntimeDependency:false, ProductionTrusted:false,
		DeploymentAuthority:false, HardwareAuthority:false, RequestCount:requestCount,
	}
	payload, err := json.Marshal(result); if err != nil { panic(err) }; payload = append(payload, '\n')
	if *output == "" { fmt.Print(string(payload)); return }
	if err = os.WriteFile(*output, payload, 0644); err != nil { panic(err) }
}
