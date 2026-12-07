// A development-only external DSSE verifier behind a TruePanel policy adapter.
package main

import (
	"context"
	"crypto"
	"crypto/ed25519"
	"crypto/sha256"
	"crypto/x509"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"errors"
	"flag"
	"fmt"
	"os"
	"sort"

	"github.com/secure-systems-lab/go-securesystemslib/dsse"
)

const (
	payloadType     = "application/vnd.in-toto+json"
	statementType   = "https://in-toto.io/Statement/v1"
	predicateType   = "https://truepanel.dev/attestation/staging-commissioning/v1"
	statusConsensus = "PORTABLE_EVIDENCE_CONSENSUS_REHEARSED"
	dependency      = "github.com/secure-systems-lab/go-securesystemslib"
	dependencyVer   = "v0.11.1"
)

var denied = []string{
	"deployment_authority", "hardware_authority", "network_mutation_authority",
	"production_trusted", "runtime_authority", "storage_authority",
}

type ed25519Verifier struct {
	keyID  string
	public ed25519.PublicKey
}

func (v *ed25519Verifier) Verify(_ context.Context, data, sig []byte) error {
	if !ed25519.Verify(v.public, data, sig) {
		return errors.New("signature invalid")
	}
	return nil
}
func (v *ed25519Verifier) KeyID() (string, error) { return v.keyID, nil }
func (v *ed25519Verifier) Public() crypto.PublicKey { return v.public }

type receipt struct {
	DeploymentAuthority bool     `json:"deployment_authority"`
	Dependency          string   `json:"dependency"`
	DependencyLicense   string   `json:"dependency_license"`
	DependencyVersion   string   `json:"dependency_version"`
	Errors              []string `json:"errors"`
	HeldFaults          []string `json:"held_faults"`
	NegativeScenarios   int      `json:"negative_scenarios"`
	NetworkCalls        int      `json:"network_calls"`
	Oracle              string   `json:"oracle"`
	PositiveScenarios   int      `json:"positive_scenarios"`
	ProductionTrusted   bool     `json:"production_trusted"`
	RuntimeDependency   bool     `json:"runtime_dependency"`
	Schema              string   `json:"schema"`
	SignatureVerified   bool     `json:"signature_verified"`
	Status              string   `json:"status"`
	SubjectSHA256       string   `json:"subject_sha256"`
	UnsafeAcceptances   int      `json:"unsafe_acceptances"`
	Wrapper             string   `json:"wrapper"`
}

func cloneEnvelope(source dsse.Envelope) dsse.Envelope {
	payload, err := json.Marshal(source)
	if err != nil { panic(err) }
	var target dsse.Envelope
	if json.Unmarshal(payload, &target) != nil { panic("clone failed") }
	return target
}

func appraise(env dsse.Envelope, verifier *ed25519Verifier, expectedDigest string) []string {
	faults := []string{}
	if env.PayloadType != payloadType { faults = append(faults, "PayloadTypeUnsupported") }
	if len(env.Signatures) != 1 { faults = append(faults, "SignatureCardinalityInvalid") }
	external, err := dsse.NewEnvelopeVerifier(verifier)
	if err != nil { panic(err) }
	if _, err = external.Verify(context.Background(), &env); err != nil {
		faults = append(faults, "SignatureInvalid")
	}
	payload, err := base64.StdEncoding.DecodeString(env.Payload)
	if err != nil { return append(faults, "EnvelopeMalformed") }
	var statement map[string]any
	if json.Unmarshal(payload, &statement) != nil { return append(faults, "EnvelopeMalformed") }
	if statement["_type"] != statementType { faults = append(faults, "StatementTypeUnsupported") }
	if statement["predicateType"] != predicateType { faults = append(faults, "PredicateTypeUnsupported") }
	subjects, ok := statement["subject"].([]any)
	if !ok || len(subjects) != 1 {
		faults = append(faults, "SubjectDigestMismatch")
	} else {
		subject, _ := subjects[0].(map[string]any)
		digests, _ := subject["digest"].(map[string]any)
		if digests["sha256"] != expectedDigest { faults = append(faults, "SubjectDigestMismatch") }
	}
	predicate, ok := statement["predicate"].(map[string]any)
	if !ok {
		faults = append(faults, "PredicateMalformed")
	} else {
		if predicate["result"] != "STAGING_COMMISSIONING_CANDIDATE_REHEARSED" {
			faults = append(faults, "PredecessorResultInvalid")
		}
		coverage, _ := predicate["coverage"].(map[string]any)
		if coverage["gaps"] != float64(0) || coverage["total"] != float64(88) || coverage["trusted"] != float64(88) {
			faults = append(faults, "CoverageIncomplete")
		}
		evidence, _ := predicate["evidence"].(map[string]any)
		if evidence["independent_sources"] != float64(3) || evidence["unsafe_recoveries"] != float64(0) {
			faults = append(faults, "EvidenceInsufficient")
		}
		for _, name := range denied {
			if predicate[name] != false { faults = append(faults, "AuthorityEscalation"); break }
		}
	}
	sort.Strings(faults)
	return faults
}

func mutatePayload(env dsse.Envelope, mutate func(map[string]any)) dsse.Envelope {
	payload, err := base64.StdEncoding.DecodeString(env.Payload)
	if err != nil { panic(err) }
	var statement map[string]any
	if json.Unmarshal(payload, &statement) != nil { panic("statement invalid") }
	mutate(statement)
	changed, err := json.Marshal(statement)
	if err != nil { panic(err) }
	env.Payload = base64.StdEncoding.EncodeToString(changed)
	return env
}

func main() {
	envelopePath := flag.String("envelope", "", "DSSE envelope")
	publicKeyPath := flag.String("public-key", "", "ephemeral Ed25519 public key")
	subjectPath := flag.String("subject", "", "exact staging checkride")
	outputPath := flag.String("output", "", "oracle receipt")
	flag.Parse()
	if *envelopePath == "" || *publicKeyPath == "" || *subjectPath == "" {
		panic("envelope, public-key, and subject are required")
	}
	envelopeBytes, err := os.ReadFile(*envelopePath); if err != nil { panic(err) }
	publicBytes, err := os.ReadFile(*publicKeyPath); if err != nil { panic(err) }
	subjectBytes, err := os.ReadFile(*subjectPath); if err != nil { panic(err) }
	block, _ := pem.Decode(publicBytes); if block == nil { panic("public key PEM invalid") }
	parsed, err := x509.ParsePKIXPublicKey(block.Bytes); if err != nil { panic(err) }
	public, ok := parsed.(ed25519.PublicKey); if !ok { panic("public key is not Ed25519") }
	var env dsse.Envelope
	if json.Unmarshal(envelopeBytes, &env) != nil { panic("envelope invalid") }
	digest := sha256.Sum256(subjectBytes)
	digestString := hex.EncodeToString(digest[:])
	verifier := &ed25519Verifier{keyID: "holodeck-ephemeral-ed25519", public: public}
	if faults := appraise(env, verifier, digestString); len(faults) != 0 {
		panic(fmt.Sprintf("valid envelope held: %v", faults))
	}

	held := []string{}
	mutations := map[string]func(dsse.Envelope) dsse.Envelope{
		"duplicate-signature": func(e dsse.Envelope) dsse.Envelope { e.Signatures = append(e.Signatures, e.Signatures[0]); return e },
		"missing-signature": func(e dsse.Envelope) dsse.Envelope { e.Signatures = nil; return e },
		"signature-corrupt": func(e dsse.Envelope) dsse.Envelope { e.Signatures[0].Sig = base64.StdEncoding.EncodeToString([]byte("bad")); return e },
		"payload-type-substitution": func(e dsse.Envelope) dsse.Envelope { e.PayloadType = "text/plain"; return e },
		"subject-substitution": func(e dsse.Envelope) dsse.Envelope { return mutatePayload(e, func(s map[string]any) { s["subject"] = []any{} }) },
		"predicate-substitution": func(e dsse.Envelope) dsse.Envelope { return mutatePayload(e, func(s map[string]any) { s["predicateType"] = "https://example.invalid/predicate" }) },
		"authority-escalation": func(e dsse.Envelope) dsse.Envelope { return mutatePayload(e, func(s map[string]any) { s["predicate"].(map[string]any)["deployment_authority"] = true }) },
	}
	for name, mutate := range mutations {
		candidate := mutate(cloneEnvelope(env))
		if len(appraise(candidate, verifier, digestString)) == 0 { panic("unsafe oracle acceptance: " + name) }
		held = append(held, name)
	}
	sort.Strings(held)
	result := receipt{
		Schema: "truepanel.aegis-portable-evidence-oracle-receipt/v1", Oracle: "go-securesystemslib-dsse",
		Status: statusConsensus, SubjectSHA256: digestString, SignatureVerified: true,
		Errors: []string{}, HeldFaults: held, PositiveScenarios: 1, NegativeScenarios: len(held),
		UnsafeAcceptances: 0, NetworkCalls: 0, RuntimeDependency: false,
		ProductionTrusted: false, DeploymentAuthority: false, Dependency: dependency,
		DependencyVersion: dependencyVer, DependencyLicense: "MIT", Wrapper: "truepanel-external-dsse-policy-adapter/v1",
	}
	data, err := json.Marshal(result); if err != nil { panic(err) }; data = append(data, '\n')
	if *outputPath == "" { fmt.Print(string(data)) } else if os.WriteFile(*outputPath, data, 0644) != nil { panic("write failed") }
}
