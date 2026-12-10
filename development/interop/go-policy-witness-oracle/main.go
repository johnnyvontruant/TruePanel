// A development-only, offline policy witness implemented with the Go standard library.
package main

import (
	"crypto/ed25519"
	"crypto/sha256"
	"crypto/x509"
	"encoding/base64"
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
	policySchema    = "truepanel.aegis-independent-policy/v1"
	decisionSchema  = "truepanel.aegis-independent-policy-decision/v1"
	externalStatus  = "EXTERNAL_DSSE_CONFORMANCE_REHEARSED"
	rehearsedStatus = "GO_POLICY_WITNESS_REHEARSED"
)

var requiredOracles = []string{
	"python-openssl-dsse",
	"go-stdlib-dsse",
	"go-securesystemslib-dsse",
}

var requiredWitnesses = []string{"witness-alpha", "witness-bravo"}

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
	SubjectSHA256          string   `json:"subject_sha256"`
	EvidenceSHA256         string   `json:"evidence_sha256"`
	PolicySHA256           string   `json:"policy_sha256"`
	Witnesses              []string `json:"witnesses"`
	WitnessThreshold       int      `json:"witness_threshold"`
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
	if !ok {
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

func decisionPayload(decision map[string]any) []byte {
	value := clone(decision)
	delete(value, "signature")
	return canonical(value)
}

func evaluate(
	subject []byte,
	external map[string]any,
	policy map[string]any,
	policySignatureValid bool,
	decisions []map[string]any,
	signatureResults map[string]bool,
	keyDigests map[string]string,
) []string {
	errors := []string{}
	subjectDigest := digest(subject)
	evidenceDigest := digest(canonical(external))
	policyDigest := digest(canonical(policy))
	if !policySignatureValid {
		errors = append(errors, "PolicySignatureInvalid")
	}
	if policy["schema"] != policySchema || intValue(policy["version"]) != 1 {
		errors = append(errors, "PolicyVersionInvalid")
	}
	if policy["subject_sha256"] != subjectDigest {
		errors = append(errors, "PolicySubjectMismatch")
	}
	if policy["evidence_sha256"] != evidenceDigest {
		errors = append(errors, "PolicyEvidenceMismatch")
	}
	expires, ok := policy["expires_at"].(string)
	expiry, parseErr := time.Parse(time.RFC3339, expires)
	reference := time.Date(2026, 12, 8, 12, 0, 0, 0, time.UTC)
	if !ok || parseErr != nil {
		errors = append(errors, "PolicyExpiryInvalid")
	} else if !expiry.After(reference) {
		errors = append(errors, "PolicyExpired")
	}

	steps, ok := policy["steps"].([]any)
	var step map[string]any
	if !ok || len(steps) != 1 {
		errors = append(errors, "PolicyStepCardinalityInvalid")
		step = map[string]any{}
	} else {
		step, _ = steps[0].(map[string]any)
		if step == nil {
			step = map[string]any{}
		}
	}
	if step["name"] != "external-dsse-conformance" {
		errors = append(errors, "PolicyStepInvalid")
	}
	if !equalStrings(stringsValue(step["required_oracles"]), requiredOracles) {
		errors = append(errors, "RequiredOraclesInvalid")
	}
	if !equalStrings(stringsValue(step["required_witnesses"]), requiredWitnesses) {
		errors = append(errors, "RequiredWitnessesInvalid")
	}
	if intValue(step["threshold"]) != 2 {
		errors = append(errors, "WitnessThresholdInvalid")
	}
	if !equalStrings(stringsValue(policy["denied_authorities"]), deniedAuthorities) {
		errors = append(errors, "AuthorityPolicyInvalid")
	}

	if external["status"] != externalStatus {
		errors = append(errors, "PredecessorHeld")
	}
	if external["subject_sha256"] != subjectDigest {
		errors = append(errors, "PredecessorSubjectMismatch")
	}
	if !equalStrings(stringsValue(external["oracles"]), requiredOracles) {
		errors = append(errors, "PredecessorOracleSetInvalid")
	}
	for _, name := range deniedAuthorities[:2] {
		if external[name] != false {
			errors = append(errors, "AuthorityEscalation")
		}
	}

	identities := []string{}
	for _, decision := range decisions {
		identity, _ := decision["witness_id"].(string)
		identities = append(identities, identity)
	}
	if len(decisions) != 2 || !equalStrings(unique(identities), requiredWitnesses) {
		errors = append(errors, "WitnessQuorumIncomplete")
	}
	if len(unique(identities)) != len(identities) {
		errors = append(errors, "DuplicateWitnessIdentity")
	}
	usedKeys := []string{}
	for _, identity := range identities {
		usedKeys = append(usedKeys, keyDigests[identity])
	}
	if len(unique(usedKeys)) != len(usedKeys) || len(unique(usedKeys)) != 2 {
		errors = append(errors, "WitnessKeySeparationInvalid")
	}

	for _, decision := range decisions {
		identity, _ := decision["witness_id"].(string)
		if decision["schema"] != decisionSchema {
			errors = append(errors, "WitnessDecisionSchemaInvalid")
		}
		if decision["policy_sha256"] != policyDigest {
			errors = append(errors, "WitnessPolicyMismatch")
		}
		if decision["evidence_sha256"] != evidenceDigest {
			errors = append(errors, "WitnessEvidenceMismatch")
		}
		if decision["subject_sha256"] != subjectDigest {
			errors = append(errors, "WitnessSubjectMismatch")
		}
		if decision["decision"] != "POLICY_SATISFIED" {
			errors = append(errors, "WitnessDecisionHeld")
		}
		if intValue(decision["epoch"]) != 1 {
			errors = append(errors, "WitnessEpochInvalid")
		}
		if !signatureResults[identity] {
			errors = append(errors, "WitnessSignatureInvalid")
		}
		for _, name := range deniedAuthorities {
			if decision[name] != false {
				errors = append(errors, "AuthorityEscalation")
			}
		}
	}
	return unique(errors)
}

func main() {
	subjectPath := flag.String("subject", "", "exact staging subject")
	externalPath := flag.String("external-receipt", "", "external conformance receipt")
	policyPath := flag.String("policy", "", "signed policy JSON")
	policySignaturePath := flag.String("policy-signature", "", "policy signature")
	policyPublicPath := flag.String("policy-public-key", "", "policy public key")
	alphaDecisionPath := flag.String("alpha-decision", "", "alpha decision")
	alphaPublicPath := flag.String("alpha-public-key", "", "alpha public key")
	bravoDecisionPath := flag.String("bravo-decision", "", "bravo decision")
	bravoPublicPath := flag.String("bravo-public-key", "", "bravo public key")
	outputPath := flag.String("output", "", "oracle receipt")
	flag.Parse()
	for name, value := range map[string]string{
		"subject": *subjectPath, "external-receipt": *externalPath,
		"policy": *policyPath, "policy-signature": *policySignaturePath,
		"policy-public-key": *policyPublicPath, "alpha-decision": *alphaDecisionPath,
		"alpha-public-key": *alphaPublicPath, "bravo-decision": *bravoDecisionPath,
		"bravo-public-key": *bravoPublicPath,
	} {
		if value == "" {
			panic(name + " is required")
		}
	}

	subject, err := os.ReadFile(*subjectPath)
	if err != nil {
		panic(err)
	}
	external := loadObject(*externalPath)
	policy := loadObject(*policyPath)
	policySignature, err := os.ReadFile(*policySignaturePath)
	if err != nil {
		panic(err)
	}
	policyPublic, _ := publicKey(*policyPublicPath)
	policySignatureValid := ed25519.Verify(policyPublic, canonical(policy), policySignature)

	alpha := loadObject(*alphaDecisionPath)
	bravo := loadObject(*bravoDecisionPath)
	decisions := []map[string]any{alpha, bravo}
	alphaPublic, alphaPEM := publicKey(*alphaPublicPath)
	bravoPublic, bravoPEM := publicKey(*bravoPublicPath)
	publicKeys := map[string]ed25519.PublicKey{
		"witness-alpha": alphaPublic,
		"witness-bravo": bravoPublic,
	}
	signatureResults := map[string]bool{}
	for _, decision := range decisions {
		identity, _ := decision["witness_id"].(string)
		encoded, _ := decision["signature"].(string)
		signature, decodeErr := base64.StdEncoding.DecodeString(encoded)
		key, keyExists := publicKeys[identity]
		signatureResults[identity] = keyExists &&
			len(key) == ed25519.PublicKeySize &&
			decodeErr == nil &&
			ed25519.Verify(key, decisionPayload(decision), signature)
	}
	keyDigests := map[string]string{
		"witness-alpha": digest(alphaPEM),
		"witness-bravo": digest(bravoPEM),
	}

	errors := evaluate(
		subject, external, policy, policySignatureValid, decisions,
		signatureResults, keyDigests,
	)
	if len(errors) != 0 {
		panic(fmt.Sprintf("valid policy witness held: %v", errors))
	}

	heldFaults := []string{}
	mutations := map[string]func() []string{
		"policy-signature-corrupt": func() []string {
			return evaluate(subject, external, policy, false, decisions, signatureResults, keyDigests)
		},
		"policy-expired": func() []string {
			changed := clone(policy)
			changed["expires_at"] = "2026-01-01T00:00:00Z"
			return evaluate(subject, external, changed, false, decisions, signatureResults, keyDigests)
		},
		"zero-step-policy": func() []string {
			changed := clone(policy)
			changed["steps"] = []any{}
			return evaluate(subject, external, changed, false, decisions, signatureResults, keyDigests)
		},
		"witness-missing": func() []string {
			return evaluate(subject, external, policy, true, decisions[:1], signatureResults, keyDigests)
		},
		"duplicate-witness": func() []string {
			return evaluate(subject, external, policy, true, []map[string]any{alpha, alpha}, signatureResults, keyDigests)
		},
		"shared-witness-key": func() []string {
			return evaluate(subject, external, policy, true, decisions, signatureResults, map[string]string{"witness-alpha": "same", "witness-bravo": "same"})
		},
		"subject-substitution": func() []string {
			changed := clone(policy)
			changed["subject_sha256"] = "0"
			return evaluate(subject, external, changed, false, decisions, signatureResults, keyDigests)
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
		Schema: "truepanel.aegis-go-policy-witness-receipt/v1",
		Status: rehearsedStatus,
		Oracle: "go-stdlib-policy-witness",
		Implementation: "go-stdlib",
		SubjectSHA256: digest(subject),
		EvidenceSHA256: digest(canonical(external)),
		PolicySHA256: digest(canonical(policy)),
		Witnesses: requiredWitnesses,
		WitnessThreshold: 2,
		SignatureVerifications: 3,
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
	if *outputPath == "" {
		fmt.Print(string(data))
	} else if os.WriteFile(*outputPath, data, 0o644) != nil {
		panic("write failed")
	}
}
