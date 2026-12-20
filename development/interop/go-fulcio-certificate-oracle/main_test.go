package main

import (
	"crypto/ed25519"
	"crypto/rand"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/base64"
	"encoding/json"
	"math/big"
	"strings"
	"testing"
	"time"

	fulciocert "github.com/sigstore/fulcio/pkg/certificate"
)

func testBundle(t *testing.T, mutate func([]pkix.Extension) []pkix.Extension) []byte {
	t.Helper()
	_, private, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	extensions, err := (fulciocert.Extensions{
		Issuer:                              "https://token.actions.githubusercontent.com",
		BuildSignerURI:                      "https://github.com/example/project/.github/workflows/builder.yml@refs/heads/main",
		BuildSignerDigest:                   strings.Repeat("a", 40),
		RunnerEnvironment:                   "github-hosted",
		SourceRepositoryURI:                 "https://github.com/example/project",
		SourceRepositoryDigest:              strings.Repeat("a", 40),
		SourceRepositoryRef:                 "refs/heads/main",
		SourceRepositoryIdentifier:          "123",
		SourceRepositoryOwnerURI:            "https://github.com/example",
		SourceRepositoryOwnerIdentifier:     "456",
		BuildConfigURI:                      "https://github.com/example/project/.github/workflows/ci.yml@refs/heads/main",
		BuildConfigDigest:                   strings.Repeat("a", 40),
		BuildTrigger:                        "pull_request",
		RunInvocationURI:                    "https://github.com/example/project/actions/runs/1/attempts/1",
		SourceRepositoryVisibilityAtSigning: "public",
		DeploymentEnvironment:               "",
		Subject:                             "repo:example/project:pull_request",
	}).Render()
	if err != nil {
		t.Fatal(err)
	}
	if mutate != nil {
		extensions = mutate(extensions)
	}
	template := &x509.Certificate{
		SerialNumber:    big.NewInt(1),
		Subject:         pkix.Name{CommonName: "fixture"},
		NotBefore:       time.Unix(1, 0),
		NotAfter:        time.Unix(2, 0),
		ExtraExtensions: extensions,
	}
	der, err := x509.CreateCertificate(rand.Reader, template, template, private.Public(), private)
	if err != nil {
		t.Fatal(err)
	}
	value := map[string]any{
		"mediaType": "application/vnd.dev.sigstore.bundle.v0.3+json",
		"verificationMaterial": map[string]any{
			"certificate": map[string]any{
				"rawBytes": base64.StdEncoding.EncodeToString(der),
			},
		},
	}
	raw, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	return append(raw, '\n')
}

func TestParseBundleExposesCurrentFulcioClaimsWithoutGrantingAuthority(t *testing.T) {
	raw := testBundle(t, nil)
	result, err := parseBundle(raw)
	if err != nil {
		t.Fatal(err)
	}
	if result.TokenSubject != "repo:example/project:pull_request" {
		t.Fatalf("unexpected token subject: %q", result.TokenSubject)
	}
	if result.DeploymentEnvironment != "" {
		t.Fatalf("unexpected deployment environment: %q", result.DeploymentEnvironment)
	}
	if result.DependencyVersion != dependencyVersion || result.DependencyLicense != "Apache-2.0" {
		t.Fatalf("dependency provenance missing: %#v", result)
	}
	if result.SignatureVerified || result.ProductionTrusted || result.DeploymentAuthority {
		t.Fatalf("parser escalated authority: %#v", result)
	}
	if result.NetworkCalls != 0 || result.RuntimeDependency {
		t.Fatalf("oracle boundary changed: %#v", result)
	}
}

func TestParseBundleRejectsMalformedAndMissingCertificate(t *testing.T) {
	for name, raw := range map[string][]byte{
		"malformed-json":      []byte("{"),
		"missing-certificate": []byte(`{"verificationMaterial":{"certificate":{}}}`),
		"invalid-base64":      []byte(`{"verificationMaterial":{"certificate":{"rawBytes":"***"}}}`),
	} {
		t.Run(name, func(t *testing.T) {
			if _, err := parseBundle(raw); err == nil {
				t.Fatal("unsafe bundle accepted")
			}
		})
	}
}

func TestParseBundleRejectsMissingTokenSubject(t *testing.T) {
	raw := testBundle(t, func(values []pkix.Extension) []pkix.Extension {
		filtered := values[:0]
		for _, value := range values {
			if !value.Id.Equal(fulciocert.OIDTokenSubject) {
				filtered = append(filtered, value)
			}
		}
		return filtered
	})
	if _, err := parseBundle(raw); err == nil || !strings.Contains(err.Error(), "token subject") {
		t.Fatalf("missing subject did not fail closed: %v", err)
	}
}

func TestParseBundleRejectsMalformedTokenSubject(t *testing.T) {
	raw := testBundle(t, func(values []pkix.Extension) []pkix.Extension {
		for index := range values {
			if values[index].Id.Equal(fulciocert.OIDTokenSubject) {
				values[index].Value = []byte{0x0c, 0x05, 'x'}
			}
		}
		return values
	})
	if _, err := parseBundle(raw); err == nil {
		t.Fatal("malformed DER token subject accepted")
	}
}
