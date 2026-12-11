// A development-only, offline policy-root rotation verifier.
package main

import (
	"bytes"
	"crypto/ed25519"
	"crypto/sha256"
	"crypto/x509"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"flag"
	"fmt"
	"os"
	"sort"
	"time"
)

const (
	rootSchema      = "truepanel.aegis-policy-root/v1"
	rehearsedStatus = "GO_POLICY_ROOT_ROTATION_REHEARSED"
)

var deniedAuthorities = []string{
	"production_trusted",
	"deployment_authority",
	"runtime_authority",
	"network_mutation_authority",
	"storage_authority",
	"hardware_authority",
}

type receipt struct {
	Schema                 string   `json:"schema"`
	Status                 string   `json:"status"`
	Oracle                 string   `json:"oracle"`
	Implementation         string   `json:"implementation"`
	PolicySHA256           string   `json:"policy_sha256"`
	RootV1SHA256           string   `json:"root_v1_sha256"`
	RootV2SHA256           string   `json:"root_v2_sha256"`
	Versions               []int    `json:"versions"`
	ActiveKeySHA256        []string `json:"active_key_sha256"`
	RevokedKeySHA256       []string `json:"revoked_key_sha256"`
	SignatureVerifications int      `json:"signature_verifications"`
	HeldFaults             []string `json:"held_faults"`
	PositiveScenarios      int      `json:"positive_scenarios"`
	NegativeScenarios      int      `json:"negative_scenarios"`
	Errors                 []string `json:"errors"`
	ProductionTrusted      bool     `json:"production_trusted"`
	DeploymentAuthority    bool     `json:"deployment_authority"`
	RuntimeDependency      bool     `json:"runtime_dependency"`
	NetworkCalls           int      `json:"network_calls"`
	UnsafeAcceptances      int      `json:"unsafe_acceptances"`
}

func canonical(value any) []byte {
	data, err := json.Marshal(value)
	if err != nil {
		panic(err)
	}
	return data
}

func digest(value []byte) string {
	sum := sha256.Sum256(value)
	return hex.EncodeToString(sum[:])
}

func loadObject(path string) map[string]any {
	data, err := os.ReadFile(path)
	if err != nil {
		panic(err)
	}
	var value map[string]any
	if json.Unmarshal(data, &value) != nil {
		panic("JSON object invalid: " + path)
	}
	return value
}

func publicKey(path string) (ed25519.PublicKey, []byte) {
	data, err := os.ReadFile(path)
	if err != nil {
		panic(err)
	}
	block, _ := pem.Decode(data)
	if block == nil {
		panic("public key PEM invalid: " + path)
	}
	parsed, err := x509.ParsePKIXPublicKey(block.Bytes)
	if err != nil {
		panic(err)
	}
	key, ok := parsed.(ed25519.PublicKey)
	if !ok {
		panic("public key is not Ed25519: " + path)
	}
	return key, data
}

func stringsValue(value any) []string {
	items, ok := value.([]any)
	if !ok {
		return nil
	}
	result := make([]string, 0, len(items))
	for _, item := range items {
		text, ok := item.(string)
		if !ok {
			return nil
		}
		result = append(result, text)
	}
	return result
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

func intValue(value any) int {
	number, ok := value.(float64)
	if !ok || number != float64(int(number)) {
		return -1
	}
	return int(number)
}

func unique(values []string) []string {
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

func clone(value map[string]any) map[string]any {
	var result map[string]any
	if json.Unmarshal(canonical(value), &result) != nil {
		panic("clone failed")
	}
	return result
}

func evaluate(
	policy []byte,
	rootV1 map[string]any,
	rootV2 map[string]any,
	oldKeyDigest string,
	newKeyDigest string,
	policySignatureValid bool,
	rootV1SignatureValid bool,
	rootV2OldSignatureValid bool,
	rootV2NewSignatureValid bool,
) []string {
	errors := []string{}
	policyDigest := digest(policy)
	rootV1Digest := digest(canonical(rootV1))
	if !policySignatureValid {
		errors = append(errors, "PolicySignatureInvalid")
	}
	if !rootV1SignatureValid {
		errors = append(errors, "BootstrapRootSignatureInvalid")
	}
	if !rootV2OldSignatureValid {
		errors = append(errors, "PredecessorThresholdUnsatisfied")
	}
	if !rootV2NewSignatureValid {
		errors = append(errors, "SuccessorThresholdUnsatisfied")
	}

	for index, root := range []map[string]any{rootV1, rootV2} {
		if root["schema"] != rootSchema {
			errors = append(errors, "RootSchemaInvalid")
		}
		if root["scope"] != "aegis-recovery-policy" {
			errors = append(errors, "RootScopeInvalid")
		}
		if intValue(root["version"]) != index+1 {
			errors = append(errors, "RootVersionNonContiguous")
		}
		if intValue(root["threshold"]) != 1 {
			errors = append(errors, "RootThresholdInvalid")
		}
		if root["policy_sha256"] != policyDigest {
			errors = append(errors, "PolicyDigestMismatch")
		}
		if !equalStrings(stringsValue(root["denied_authorities"]), deniedAuthorities) {
			errors = append(errors, "AuthorityPolicyInvalid")
		}
		expires, ok := root["expires_at"].(string)
		expiry, parseErr := time.Parse(time.RFC3339, expires)
		reference := time.Date(2026, 12, 10, 12, 0, 0, 0, time.UTC)
		if !ok || parseErr != nil {
			errors = append(errors, "RootExpiryInvalid")
		} else if !expiry.After(reference) {
			errors = append(errors, "RootExpired")
		}
	}

	if rootV1["predecessor_sha256"] != nil {
		errors = append(errors, "BootstrapPredecessorInvalid")
	}
	if rootV2["predecessor_sha256"] != rootV1Digest {
		errors = append(errors, "PredecessorDigestMismatch")
	}
	if !equalStrings(stringsValue(rootV1["active_key_sha256"]), []string{oldKeyDigest}) {
		errors = append(errors, "BootstrapKeySetInvalid")
	}
	if len(stringsValue(rootV1["revoked_key_sha256"])) != 0 {
		errors = append(errors, "BootstrapRevocationInvalid")
	}
	if !equalStrings(stringsValue(rootV2["active_key_sha256"]), []string{newKeyDigest}) {
		errors = append(errors, "SuccessorKeySetInvalid")
	}
	if !equalStrings(stringsValue(rootV2["revoked_key_sha256"]), []string{oldKeyDigest}) {
		errors = append(errors, "PredecessorRevocationMissing")
	}
	if oldKeyDigest == newKeyDigest {
		errors = append(errors, "RootKeyReuse")
	}
	for _, key := range stringsValue(rootV2["active_key_sha256"]) {
		if key == oldKeyDigest {
			errors = append(errors, "RevokedKeyStillActive")
		}
	}
	return unique(errors)
}

func main() {
	bundle := flag.String("bundle", "", "public policy witness bundle")
	output := flag.String("output", "", "oracle receipt")
	flag.Parse()
	if *bundle == "" || *output == "" {
		panic("bundle and output are required")
	}

	policy, err := os.ReadFile(*bundle + "/policy.json")
	if err != nil {
		panic(err)
	}
	policy = bytes.TrimSuffix(policy, []byte("\n"))
	rootV1 := loadObject(*bundle + "/policy-root-v1.json")
	rootV2 := loadObject(*bundle + "/policy-root-v2.json")
	oldKey, oldPEM := publicKey(*bundle + "/policy-root-public.pem")
	newKey, newPEM := publicKey(*bundle + "/policy-root-v2-public.pem")
	readSignature := func(name string) []byte {
		value, readErr := os.ReadFile(*bundle + "/" + name)
		if readErr != nil {
			panic(readErr)
		}
		return value
	}
	policyValid := ed25519.Verify(oldKey, policy, readSignature("policy.sig"))
	rootV1Valid := ed25519.Verify(oldKey, canonical(rootV1), readSignature("policy-root-v1.sig"))
	rootV2OldValid := ed25519.Verify(oldKey, canonical(rootV2), readSignature("policy-root-v2-old.sig"))
	rootV2NewValid := ed25519.Verify(newKey, canonical(rootV2), readSignature("policy-root-v2-new.sig"))
	oldDigest := digest(oldPEM)
	newDigest := digest(newPEM)
	errors := evaluate(
		policy, rootV1, rootV2, oldDigest, newDigest,
		policyValid, rootV1Valid, rootV2OldValid, rootV2NewValid,
	)
	if len(errors) != 0 {
		panic(fmt.Sprintf("valid policy root rotation held: %v", errors))
	}

	heldFaults := []string{}
	mutations := map[string]func() []string{
		"predecessor-signature-corrupt": func() []string {
			return evaluate(policy, rootV1, rootV2, oldDigest, newDigest, policyValid, rootV1Valid, false, rootV2NewValid)
		},
		"successor-signature-corrupt": func() []string {
			return evaluate(policy, rootV1, rootV2, oldDigest, newDigest, policyValid, rootV1Valid, rootV2OldValid, false)
		},
		"version-skip": func() []string {
			changed := clone(rootV2)
			changed["version"] = 3
			return evaluate(policy, rootV1, changed, oldDigest, newDigest, policyValid, rootV1Valid, false, false)
		},
		"predecessor-substitution": func() []string {
			changed := clone(rootV2)
			changed["predecessor_sha256"] = "0"
			return evaluate(policy, rootV1, changed, oldDigest, newDigest, policyValid, rootV1Valid, false, false)
		},
		"key-reuse": func() []string {
			return evaluate(policy, rootV1, rootV2, oldDigest, oldDigest, policyValid, rootV1Valid, rootV2OldValid, rootV2NewValid)
		},
		"revocation-missing": func() []string {
			changed := clone(rootV2)
			changed["revoked_key_sha256"] = []any{}
			return evaluate(policy, rootV1, changed, oldDigest, newDigest, policyValid, rootV1Valid, false, false)
		},
		"revoked-key-active": func() []string {
			changed := clone(rootV2)
			changed["active_key_sha256"] = []any{newDigest, oldDigest}
			return evaluate(policy, rootV1, changed, oldDigest, newDigest, policyValid, rootV1Valid, false, false)
		},
		"expired-successor": func() []string {
			changed := clone(rootV2)
			changed["expires_at"] = "2026-01-01T00:00:00Z"
			return evaluate(policy, rootV1, changed, oldDigest, newDigest, policyValid, rootV1Valid, false, false)
		},
	}
	for name, mutate := range mutations {
		if len(mutate()) == 0 {
			panic("unsafe oracle acceptance: " + name)
		}
		heldFaults = append(heldFaults, name)
	}
	sort.Strings(heldFaults)
	result := receipt{
		Schema: "truepanel.aegis-go-policy-root-rotation-receipt/v1",
		Status: rehearsedStatus,
		Oracle: "go-stdlib-policy-root-rotation",
		Implementation: "go-stdlib",
		PolicySHA256: digest(policy),
		RootV1SHA256: digest(canonical(rootV1)),
		RootV2SHA256: digest(canonical(rootV2)),
		Versions: []int{1, 2},
		ActiveKeySHA256: []string{newDigest},
		RevokedKeySHA256: []string{oldDigest},
		SignatureVerifications: 4,
		HeldFaults: heldFaults,
		PositiveScenarios: 1,
		NegativeScenarios: len(heldFaults),
		Errors: []string{},
		ProductionTrusted: false,
		DeploymentAuthority: false,
		RuntimeDependency: false,
		NetworkCalls: 0,
		UnsafeAcceptances: 0,
	}
	data := append(canonical(result), '\n')
	if os.WriteFile(*output, data, 0o644) != nil {
		panic("write failed")
	}
}
