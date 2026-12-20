// A development-only Fulcio certificate extension parser behind a TruePanel receipt.
package main

import (
	"crypto/sha256"
	"crypto/x509"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"

	fulciocert "github.com/sigstore/fulcio/pkg/certificate"
)

const (
	dependency        = "github.com/sigstore/fulcio/pkg/certificate"
	dependencyVersion = "v1.10.2"
	statusParsed      = "FULCIO_CERTIFICATE_CLAIMS_PARSED"
)

type bundle struct {
	VerificationMaterial struct {
		Certificate struct {
			RawBytes string `json:"rawBytes"`
		} `json:"certificate"`
	} `json:"verificationMaterial"`
}

type receipt struct {
	Schema                              string `json:"schema"`
	Status                              string `json:"status"`
	Oracle                              string `json:"oracle"`
	Wrapper                             string `json:"wrapper"`
	Dependency                          string `json:"dependency"`
	DependencyVersion                   string `json:"dependency_version"`
	DependencyLicense                   string `json:"dependency_license"`
	BundleSHA256                        string `json:"bundle_sha256"`
	CertificateSHA256                   string `json:"certificate_sha256"`
	Issuer                              string `json:"issuer"`
	BuildSignerURI                      string `json:"build_signer_uri"`
	BuildSignerDigest                   string `json:"build_signer_digest"`
	RunnerEnvironment                   string `json:"runner_environment"`
	SourceRepositoryURI                 string `json:"source_repository_uri"`
	SourceRepositoryDigest              string `json:"source_repository_digest"`
	SourceRepositoryRef                 string `json:"source_repository_ref"`
	SourceRepositoryIdentifier          string `json:"source_repository_identifier"`
	SourceRepositoryOwnerURI            string `json:"source_repository_owner_uri"`
	SourceRepositoryOwnerIdentifier     string `json:"source_repository_owner_identifier"`
	BuildConfigURI                      string `json:"build_config_uri"`
	BuildConfigDigest                   string `json:"build_config_digest"`
	BuildTrigger                        string `json:"build_trigger"`
	RunInvocationURI                    string `json:"run_invocation_uri"`
	SourceRepositoryVisibilityAtSigning string `json:"source_repository_visibility_at_signing"`
	DeploymentEnvironment               string `json:"deployment_environment"`
	TokenSubject                        string `json:"token_subject"`
	NetworkCalls                        int    `json:"network_calls"`
	SignatureVerified                   bool   `json:"signature_verified"`
	RuntimeDependency                   bool   `json:"runtime_dependency"`
	ProductionTrusted                   bool   `json:"production_trusted"`
	DeploymentAuthority                 bool   `json:"deployment_authority"`
}

func digest(value []byte) string {
	sum := sha256.Sum256(value)
	return hex.EncodeToString(sum[:])
}

func parseBundle(raw []byte) (receipt, error) {
	var parsed bundle
	if err := json.Unmarshal(raw, &parsed); err != nil {
		return receipt{}, fmt.Errorf("bundle JSON invalid: %w", err)
	}
	if parsed.VerificationMaterial.Certificate.RawBytes == "" {
		return receipt{}, errors.New("bundle certificate missing")
	}
	certificateDER, err := base64.StdEncoding.DecodeString(
		parsed.VerificationMaterial.Certificate.RawBytes,
	)
	if err != nil {
		return receipt{}, fmt.Errorf("bundle certificate base64 invalid: %w", err)
	}
	cert, err := x509.ParseCertificate(certificateDER)
	if err != nil {
		return receipt{}, fmt.Errorf("bundle certificate DER invalid: %w", err)
	}
	extensions, err := fulciocert.ParseExtensions(cert.Extensions)
	if err != nil {
		return receipt{}, fmt.Errorf("Fulcio extensions invalid: %w", err)
	}
	if extensions.Subject == "" {
		return receipt{}, errors.New("Fulcio token subject extension missing")
	}
	return receipt{
		Schema:                              "truepanel.fulcio-certificate-oracle/v1",
		Status:                              statusParsed,
		Oracle:                              "go-fulcio-certificate",
		Wrapper:                             "truepanel-owned",
		Dependency:                          dependency,
		DependencyVersion:                   dependencyVersion,
		DependencyLicense:                   "Apache-2.0",
		BundleSHA256:                        digest(raw),
		CertificateSHA256:                   digest(certificateDER),
		Issuer:                              extensions.Issuer,
		BuildSignerURI:                      extensions.BuildSignerURI,
		BuildSignerDigest:                   extensions.BuildSignerDigest,
		RunnerEnvironment:                   extensions.RunnerEnvironment,
		SourceRepositoryURI:                 extensions.SourceRepositoryURI,
		SourceRepositoryDigest:              extensions.SourceRepositoryDigest,
		SourceRepositoryRef:                 extensions.SourceRepositoryRef,
		SourceRepositoryIdentifier:          extensions.SourceRepositoryIdentifier,
		SourceRepositoryOwnerURI:            extensions.SourceRepositoryOwnerURI,
		SourceRepositoryOwnerIdentifier:     extensions.SourceRepositoryOwnerIdentifier,
		BuildConfigURI:                      extensions.BuildConfigURI,
		BuildConfigDigest:                   extensions.BuildConfigDigest,
		BuildTrigger:                        extensions.BuildTrigger,
		RunInvocationURI:                    extensions.RunInvocationURI,
		SourceRepositoryVisibilityAtSigning: extensions.SourceRepositoryVisibilityAtSigning,
		DeploymentEnvironment:               extensions.DeploymentEnvironment,
		TokenSubject:                        extensions.Subject,
		NetworkCalls:                        0,
		SignatureVerified:                   false,
		RuntimeDependency:                   false,
		ProductionTrusted:                   false,
		DeploymentAuthority:                 false,
	}, nil
}

func main() {
	bundlePath := flag.String("bundle", "", "Sigstore bundle JSON")
	outputPath := flag.String("output", "", "TruePanel oracle receipt JSON")
	flag.Parse()
	if *bundlePath == "" || *outputPath == "" {
		panic("bundle and output are required")
	}
	raw, err := os.ReadFile(*bundlePath)
	if err != nil {
		panic(err)
	}
	result, err := parseBundle(raw)
	if err != nil {
		panic(err)
	}
	encoded, err := json.Marshal(result)
	if err != nil {
		panic(err)
	}
	encoded = append(encoded, '\n')
	if err := os.WriteFile(*outputPath, encoded, 0o600); err != nil {
		panic(err)
	}
}
