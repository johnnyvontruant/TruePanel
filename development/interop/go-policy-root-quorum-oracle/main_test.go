package main

import (
	"crypto/sha256"
	"encoding/hex"
	"sort"
	"testing"
	"time"
)

func testDigest(text string) string {
	sum := sha256.Sum256([]byte(text))
	return hex.EncodeToString(sum[:])
}

func fixture() ([]byte, manifest, []signatureResult) {
	root := []byte(`{"schema":"truepanel.aegis-policy-root/v1","version":2}`)
	signers := []string{}
	for index := 0; index < 5; index++ {
		signers = append(signers, testDigest(string(rune('a'+index))))
	}
	sort.Strings(signers)
	proposal := manifest{
		AuthorizedSignerSHA256: signers,
		CeremonyID: "aegis-policy-root-v2-approval",
		DeniedAuthorities: deniedAuthorities,
		ExpiresAt: "2027-06-01T00:00:00Z",
		Generation: 1,
		RootV2SHA256: digest(root),
		Schema: manifestSchema,
		Threshold: requiredThreshold,
	}
	signatures := []signatureResult{
		{SignerSHA256: signers[0], Valid: true},
		{SignerSHA256: signers[1], Valid: true},
		{SignerSHA256: signers[2], Valid: true},
	}
	return root, proposal, signatures
}

func cloneManifest(value manifest) manifest {
	value.AuthorizedSignerSHA256 = append([]string{}, value.AuthorizedSignerSHA256...)
	value.DeniedAuthorities = append([]string{}, value.DeniedAuthorities...)
	return value
}

func TestQuorumPolicyCorpus(t *testing.T) {
	root, proposal, signatures := fixture()
	reference := time.Date(2026, 12, 12, 12, 0, 0, 0, time.UTC)
	assert := func(name string, candidate manifest, candidateRoot []byte, candidateSignatures []signatureResult, predecessor string, canonicalOK bool, want string) {
		t.Helper()
		errors, _ := evaluate(candidate, candidateRoot, candidateSignatures, predecessor, canonicalOK, reference)
		if want == "" && len(errors) != 0 {
			t.Fatalf("%s unexpectedly held: %v", name, errors)
		}
		if want != "" {
			for _, item := range errors {
				if item == want {
					return
				}
			}
			t.Fatalf("%s missing %s: %v", name, want, errors)
		}
	}
	assert("valid", proposal, root, signatures, "POLICY_ROOT_ROTATION_REHEARSED", true, "")
	assert("predecessor", proposal, root, signatures, "POLICY_ROOT_ROTATION_HOLD", true, "PredecessorRotationHeld")
	assert("insufficient", proposal, root, signatures[:2], "POLICY_ROOT_ROTATION_REHEARSED", true, "QuorumUnsatisfied")
	invalid := append([]signatureResult{}, signatures...)
	invalid[2].Valid = false
	assert("invalid", proposal, root, invalid, "POLICY_ROOT_ROTATION_REHEARSED", true, "SignatureInvalid")
	duplicate := []signatureResult{signatures[0], signatures[1], signatures[1]}
	assert("duplicate", proposal, root, duplicate, "POLICY_ROOT_ROTATION_REHEARSED", true, "DuplicateSigner")
	unauthorized := append([]signatureResult{}, signatures[:2]...)
	unauthorized = append(unauthorized, signatureResult{SignerSHA256: testDigest("unauthorized"), Valid: true})
	assert("unauthorized", proposal, root, unauthorized, "POLICY_ROOT_ROTATION_REHEARSED", true, "UnauthorizedSigner")
	assert("root", proposal, []byte("substituted"), signatures, "POLICY_ROOT_ROTATION_REHEARSED", true, "RootDigestMismatch")
	generation := cloneManifest(proposal)
	generation.Generation = 2
	assert("generation", generation, root, signatures, "POLICY_ROOT_ROTATION_REHEARSED", true, "CeremonyGenerationInvalid")
	roster := cloneManifest(proposal)
	roster.AuthorizedSignerSHA256 = []string{proposal.AuthorizedSignerSHA256[0], proposal.AuthorizedSignerSHA256[0], proposal.AuthorizedSignerSHA256[0], proposal.AuthorizedSignerSHA256[0], proposal.AuthorizedSignerSHA256[0]}
	assert("roster", roster, root, signatures, "POLICY_ROOT_ROTATION_REHEARSED", true, "SignerRosterNotUnique")
	threshold := cloneManifest(proposal)
	threshold.Threshold = 2
	assert("threshold", threshold, root, signatures, "POLICY_ROOT_ROTATION_REHEARSED", true, "ThresholdPolicyInvalid")
	expired := cloneManifest(proposal)
	expired.ExpiresAt = "2026-01-01T00:00:00Z"
	assert("expired", expired, root, signatures, "POLICY_ROOT_ROTATION_REHEARSED", true, "CeremonyExpired")
	authority := cloneManifest(proposal)
	authority.DeniedAuthorities = nil
	assert("authority", authority, root, signatures, "POLICY_ROOT_ROTATION_REHEARSED", true, "AuthorityPolicyInvalid")
	assert("canonical", proposal, root, signatures, "POLICY_ROOT_ROTATION_REHEARSED", false, "ManifestNotCanonical")
}
