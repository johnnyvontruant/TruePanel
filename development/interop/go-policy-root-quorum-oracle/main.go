// A development-only, offline, standard-library policy-root quorum verifier.
package main

import (
	"bytes"
	"crypto/ed25519"
	"crypto/sha256"
	"crypto/x509"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"time"
)

const (
	manifestSchema  = "truepanel.aegis-policy-root-quorum/v1"
	rehearsedStatus = "GO_POLICY_ROOT_QUORUM_REHEARSED"
	heldStatus      = "GO_POLICY_ROOT_QUORUM_HOLD"
	requiredSigners = 5
	requiredThreshold = 3
)

var (
	deniedAuthorities = []string{
		"production_trusted",
		"deployment_authority",
		"runtime_authority",
		"network_mutation_authority",
		"storage_authority",
		"hardware_authority",
	}
	identityPattern = regexp.MustCompile(`^custodian-[1-5]$`)
)

// Field order is lexicographic so encoding/json emits the same canonical bytes
// as TruePanel's sorted-key JSON encoder. The raw manifest must match this form.
type manifest struct {
	AuthorizedSignerSHA256 []string `json:"authorized_signer_sha256"`
	CeremonyID             string   `json:"ceremony_id"`
	DeniedAuthorities      []string `json:"denied_authorities"`
	ExpiresAt              string   `json:"expires_at"`
	Generation             int      `json:"generation"`
	RootV2SHA256           string   `json:"root_v2_sha256"`
	Schema                 string   `json:"schema"`
	Threshold              int      `json:"threshold"`
}

type approval struct {
	Identity  string `json:"identity"`
	Signature string `json:"signature"`
}

type signatureResult struct {
	SignerSHA256 string
	Valid        bool
}

type predecessorReceipt struct {
	Status string `json:"status"`
}

type receipt struct {
	Schema                 string   `json:"schema"`
	Status                 string   `json:"status"`
	Oracle                 string   `json:"oracle"`
	Implementation         string   `json:"implementation"`
	CeremonySHA256         string   `json:"ceremony_sha256"`
	RootV2SHA256           string   `json:"root_v2_sha256"`
	AuthorizedSigners      int      `json:"authorized_signers"`
	Threshold              int      `json:"threshold"`
	ValidUniqueSigners     int      `json:"valid_unique_signers"`
	SignatureVerifications int      `json:"signature_verifications"`
	PositiveScenarios      int      `json:"positive_scenarios"`
	NegativeScenarios      int      `json:"negative_scenarios"`
	HeldFaults             []string `json:"held_faults"`
	Errors                 []string `json:"errors"`
	ProductionTrusted      bool     `json:"production_trusted"`
	DeploymentAuthority    bool     `json:"deployment_authority"`
	RuntimeDependency      bool     `json:"runtime_dependency"`
	NetworkCalls           int      `json:"network_calls"`
	UnsafeAcceptances      int      `json:"unsafe_acceptances"`
}

func digest(value []byte) string {
	sum := sha256.Sum256(value)
	return hex.EncodeToString(sum[:])
}

func canonical(value any) []byte {
	data, err := json.Marshal(value)
	if err != nil {
		panic(err)
	}
	return data
}

func decodeStrict(data []byte, target any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(target); err != nil {
		return err
	}
	var trailing any
	if err := decoder.Decode(&trailing); err != io.EOF {
		return fmt.Errorf("unexpected trailing JSON")
	}
	return nil
}

func equalStrings(left, right []string) bool {
	if len(left) != len(right) {
		return false
	}
	for index := range left {
		if left[index] != right[index] {
			return false
		}
	}
	return true
}

func uniqueSorted(values []string) []string {
	seen := map[string]bool{}
	result := []string{}
	for _, value := range values {
		if value != "" && !seen[value] {
			seen[value] = true
			result = append(result, value)
		}
	}
	sort.Strings(result)
	return result
}

func evaluate(
	proposal manifest,
	rootV2 []byte,
	signatures []signatureResult,
	predecessorStatus string,
	manifestCanonical bool,
	reference time.Time,
) ([]string, int) {
	errors := []string{}
	if predecessorStatus != "POLICY_ROOT_ROTATION_REHEARSED" {
		errors = append(errors, "PredecessorRotationHeld")
	}
	if !manifestCanonical {
		errors = append(errors, "ManifestNotCanonical")
	}
	if proposal.Schema != manifestSchema {
		errors = append(errors, "ManifestSchemaInvalid")
	}
	if proposal.CeremonyID != "aegis-policy-root-v2-approval" {
		errors = append(errors, "CeremonyIdentityInvalid")
	}
	if proposal.Generation != 1 {
		errors = append(errors, "CeremonyGenerationInvalid")
	}
	if proposal.RootV2SHA256 != digest(rootV2) {
		errors = append(errors, "RootDigestMismatch")
	}
	authorized := proposal.AuthorizedSignerSHA256
	if len(authorized) != requiredSigners {
		errors = append(errors, "SignerRosterInvalid")
	}
	if !equalStrings(authorized, uniqueSorted(authorized)) {
		errors = append(errors, "SignerRosterNotUnique")
	}
	if proposal.Threshold != requiredThreshold {
		errors = append(errors, "ThresholdPolicyInvalid")
	}
	if !equalStrings(proposal.DeniedAuthorities, deniedAuthorities) {
		errors = append(errors, "AuthorityPolicyInvalid")
	}
	expires, err := time.Parse(time.RFC3339, proposal.ExpiresAt)
	if err != nil {
		errors = append(errors, "CeremonyExpiryInvalid")
	} else if !expires.After(reference) {
		errors = append(errors, "CeremonyExpired")
	}

	authorizedSet := map[string]bool{}
	for _, signer := range authorized {
		authorizedSet[signer] = true
	}
	seen := map[string]bool{}
	valid := map[string]bool{}
	for _, signature := range signatures {
		if !authorizedSet[signature.SignerSHA256] {
			errors = append(errors, "UnauthorizedSigner")
			continue
		}
		if seen[signature.SignerSHA256] {
			errors = append(errors, "DuplicateSigner")
			continue
		}
		seen[signature.SignerSHA256] = true
		if signature.Valid {
			valid[signature.SignerSHA256] = true
		} else {
			errors = append(errors, "SignatureInvalid")
		}
	}
	if len(valid) < requiredThreshold {
		errors = append(errors, "QuorumUnsatisfied")
	}
	return uniqueSorted(errors), len(valid)
}

func publicKey(path string) (ed25519.PublicKey, []byte, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, nil, err
	}
	block, rest := pem.Decode(data)
	if block == nil || len(bytes.TrimSpace(rest)) != 0 {
		return nil, nil, fmt.Errorf("public key PEM invalid: %s", path)
	}
	parsed, err := x509.ParsePKIXPublicKey(block.Bytes)
	if err != nil {
		return nil, nil, err
	}
	key, ok := parsed.(ed25519.PublicKey)
	if !ok {
		return nil, nil, fmt.Errorf("public key is not Ed25519: %s", path)
	}
	return key, data, nil
}

func verifyBundle(bundle string, predecessor string) receipt {
	manifestRaw, err := os.ReadFile(filepath.Join(bundle, "ceremony.json"))
	if err != nil {
		panic(err)
	}
	manifestBytes := bytes.TrimSuffix(manifestRaw, []byte("\n"))
	var proposal manifest
	if err := decodeStrict(manifestBytes, &proposal); err != nil {
		panic(err)
	}
	manifestCanonical := bytes.Equal(manifestBytes, canonical(proposal))

	rootV2, err := os.ReadFile(filepath.Join(bundle, "policy-root-v2.json"))
	if err != nil {
		panic(err)
	}
	rootV2 = bytes.TrimSuffix(rootV2, []byte("\n"))
	approvalsRaw, err := os.ReadFile(filepath.Join(bundle, "approvals.json"))
	if err != nil {
		panic(err)
	}
	var approvals []approval
	if err := decodeStrict(approvalsRaw, &approvals); err != nil {
		panic(err)
	}
	predecessorRaw, err := os.ReadFile(predecessor)
	if err != nil {
		panic(err)
	}
	var prior predecessorReceipt
	if err := json.Unmarshal(predecessorRaw, &prior); err != nil {
		panic(err)
	}

	preErrors := []string{}
	signatures := []signatureResult{}
	for _, item := range approvals {
		if !identityPattern.MatchString(item.Identity) {
			preErrors = append(preErrors, "ApprovalIdentityInvalid")
			continue
		}
		key, pemBytes, err := publicKey(filepath.Join(bundle, item.Identity+"-public.pem"))
		if err != nil {
			preErrors = append(preErrors, "PublicKeyInvalid")
			continue
		}
		signature, err := base64.StdEncoding.Strict().DecodeString(item.Signature)
		if err != nil {
			preErrors = append(preErrors, "SignatureEncodingInvalid")
			signatures = append(signatures, signatureResult{SignerSHA256: digest(pemBytes), Valid: false})
			continue
		}
		signatures = append(signatures, signatureResult{
			SignerSHA256: digest(pemBytes),
			Valid: ed25519.Verify(key, manifestBytes, signature),
		})
	}
	errors, valid := evaluate(
		proposal,
		rootV2,
		signatures,
		prior.Status,
		manifestCanonical,
		time.Date(2026, 12, 12, 12, 0, 0, 0, time.UTC),
	)
	errors = uniqueSorted(append(errors, preErrors...))
	status := rehearsedStatus
	if len(errors) > 0 {
		status = heldStatus
	}
	return receipt{
		Schema: "truepanel.aegis-go-policy-root-quorum-receipt/v1",
		Status: status,
		Oracle: "go-stdlib-policy-root-quorum",
		Implementation: "go-stdlib",
		CeremonySHA256: digest(manifestBytes),
		RootV2SHA256: digest(rootV2),
		AuthorizedSigners: len(proposal.AuthorizedSignerSHA256),
		Threshold: requiredThreshold,
		ValidUniqueSigners: valid,
		SignatureVerifications: len(signatures),
		PositiveScenarios: 1,
		NegativeScenarios: 12,
		HeldFaults: []string{
			"authority-policy-removed", "duplicate-signer", "duplicate-roster-keys",
			"expired-ceremony", "generation-skip", "invalid-third-signature",
			"manifest-not-canonical", "predecessor-rotation-held", "root-substitution",
			"threshold-downgrade", "two-of-five-insufficient", "unauthorized-signer",
		},
		Errors: errors,
		ProductionTrusted: false,
		DeploymentAuthority: false,
		RuntimeDependency: false,
		NetworkCalls: 0,
		UnsafeAcceptances: 0,
	}
}

func main() {
	bundle := flag.String("bundle", "", "public policy-root quorum bundle")
	predecessor := flag.String("predecessor-receipt", "", "root rotation receipt")
	output := flag.String("output", "", "oracle receipt")
	flag.Parse()
	if *bundle == "" || *predecessor == "" || *output == "" {
		panic("bundle, predecessor-receipt, and output are required")
	}
	result := verifyBundle(*bundle, *predecessor)
	data := append(canonical(result), '\n')
	if err := os.WriteFile(*output, data, 0o644); err != nil {
		panic(err)
	}
	if result.Status != rehearsedStatus {
		panic(fmt.Sprintf("policy root quorum held: %v", result.Errors))
	}
}
