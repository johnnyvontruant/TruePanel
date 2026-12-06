// A development-only, offline and implementation-diverse DSSE policy oracle.
package main

import (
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
)

const payloadType = "application/vnd.in-toto+json"
const statementType = "https://in-toto.io/Statement/v1"
const predicateType = "https://truepanel.dev/attestation/staging-commissioning/v1"
const statusConsensus = "PORTABLE_EVIDENCE_CONSENSUS_REHEARSED"

var denied = []string{"deployment_authority", "hardware_authority", "network_mutation_authority", "production_trusted", "runtime_authority", "storage_authority"}

type signature struct { KeyID string `json:"keyid"`; Sig string `json:"sig"` }
type envelope struct { PayloadType string `json:"payloadType"`; Payload string `json:"payload"`; Signatures []signature `json:"signatures"` }
type receipt struct {
	DeploymentAuthority bool `json:"deployment_authority"`
	Errors []string `json:"errors"`
	HeldFaults []string `json:"held_faults"`
	NegativeScenarios int `json:"negative_scenarios"`
	NetworkCalls int `json:"network_calls"`
	Oracle string `json:"oracle"`
	PositiveScenarios int `json:"positive_scenarios"`
	ProductionTrusted bool `json:"production_trusted"`
	RuntimeDependency bool `json:"runtime_dependency"`
	Schema string `json:"schema"`
	SignatureVerified bool `json:"signature_verified"`
	Status string `json:"status"`
	SubjectSHA256 string `json:"subject_sha256"`
	UnsafeAcceptances int `json:"unsafe_acceptances"`
}

func pae(kind string, payload []byte) []byte { return []byte(fmt.Sprintf("DSSEv1 %d %s %d %s", len([]byte(kind)), kind, len(payload), payload)) }

func verify(env envelope, public ed25519.PublicKey, expectedDigest string) []string {
	faults := []string{}
	payload, err := base64.StdEncoding.DecodeString(env.Payload); if err != nil { return []string{"EnvelopeMalformed"} }
	if env.PayloadType != payloadType { faults = append(faults, "PayloadTypeUnsupported") }
	if len(env.Signatures) != 1 { faults = append(faults, "SignatureCardinalityInvalid")
	} else { sig, decodeErr := base64.StdEncoding.DecodeString(env.Signatures[0].Sig); if decodeErr != nil || !ed25519.Verify(public, pae(env.PayloadType, payload), sig) { faults = append(faults, "SignatureInvalid") } }
	var statement map[string]any
	if json.Unmarshal(payload, &statement) != nil { return append(faults, "EnvelopeMalformed") }
	if statement["_type"] != statementType { faults = append(faults, "StatementTypeUnsupported") }
	if statement["predicateType"] != predicateType { faults = append(faults, "PredicateTypeUnsupported") }
	subjects, ok := statement["subject"].([]any); if !ok || len(subjects) != 1 { faults = append(faults, "SubjectDigestMismatch")
	} else { subject, _ := subjects[0].(map[string]any); digests, _ := subject["digest"].(map[string]any); if digests["sha256"] != expectedDigest { faults = append(faults, "SubjectDigestMismatch") } }
	predicate, ok := statement["predicate"].(map[string]any); if !ok { faults = append(faults, "PredicateMalformed")
	} else {
		if predicate["result"] != "STAGING_COMMISSIONING_CANDIDATE_REHEARSED" { faults = append(faults, "PredecessorResultInvalid") }
		coverage, _ := predicate["coverage"].(map[string]any); if coverage["gaps"] != float64(0) || coverage["total"] != float64(88) || coverage["trusted"] != float64(88) { faults = append(faults, "CoverageIncomplete") }
		evidence, _ := predicate["evidence"].(map[string]any); if evidence["independent_sources"] != float64(3) || evidence["unsafe_recoveries"] != float64(0) { faults = append(faults, "EvidenceInsufficient") }
		for _, name := range denied { if predicate[name] != false { faults = append(faults, "AuthorityEscalation"); break } }
	}
	sort.Strings(faults); return faults
}

func main() {
	envelopePath := flag.String("envelope", "", "DSSE envelope")
	publicKeyPath := flag.String("public-key", "", "ephemeral Ed25519 public key")
	subjectPath := flag.String("subject", "", "exact staging checkride")
	outputPath := flag.String("output", "", "oracle receipt")
	flag.Parse()
	if *envelopePath == "" || *publicKeyPath == "" || *subjectPath == "" { panic("envelope, public-key, and subject are required") }
	envelopeBytes, err := os.ReadFile(*envelopePath); if err != nil { panic(err) }
	publicBytes, err := os.ReadFile(*publicKeyPath); if err != nil { panic(err) }
	subjectBytes, err := os.ReadFile(*subjectPath); if err != nil { panic(err) }
	block, _ := pem.Decode(publicBytes); if block == nil { panic("public key PEM invalid") }
	parsed, err := x509.ParsePKIXPublicKey(block.Bytes); if err != nil { panic(err) }
	public, ok := parsed.(ed25519.PublicKey); if !ok { panic(errors.New("public key is not Ed25519")) }
	var env envelope; if json.Unmarshal(envelopeBytes, &env) != nil { panic("envelope invalid") }
	digest := sha256.Sum256(subjectBytes); digestString := hex.EncodeToString(digest[:])
	faults := verify(env, public, digestString)
	if len(faults) != 0 { panic(fmt.Sprintf("valid envelope held: %v", faults)) }
	held := []string{}
	mutations := map[string]func(envelope) envelope{
		"duplicate-signature": func(e envelope) envelope { e.Signatures = append(e.Signatures, e.Signatures[0]); return e },
		"signature-corrupt": func(e envelope) envelope { e.Signatures[0].Sig = base64.StdEncoding.EncodeToString([]byte("bad")); return e },
		"payload-type-substitution": func(e envelope) envelope { e.PayloadType = "text/plain"; return e },
	}
	for name, mutate := range mutations { candidate := env; candidate.Signatures = append([]signature{}, env.Signatures...); if len(verify(mutate(candidate), public, digestString)) == 0 { panic("unsafe oracle acceptance: " + name) }; held = append(held, name) }
	sort.Strings(held)
	result := receipt{Schema:"truepanel.aegis-portable-evidence-oracle-receipt/v1", Oracle:"go-stdlib-dsse", Status:statusConsensus, SubjectSHA256:digestString, SignatureVerified:true, Errors:[]string{}, HeldFaults:held, PositiveScenarios:1, NegativeScenarios:len(held), UnsafeAcceptances:0, NetworkCalls:0, RuntimeDependency:false, ProductionTrusted:false, DeploymentAuthority:false}
	data, err := json.Marshal(result); if err != nil { panic(err) }; data = append(data, '\n')
	if *outputPath == "" { fmt.Print(string(data)) } else if os.WriteFile(*outputPath, data, 0644) != nil { panic("write failed") }
}
