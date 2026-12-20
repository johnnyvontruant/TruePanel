# Third-party notice

This development-only oracle imports `github.com/sigstore/fulcio/pkg/certificate`
at immutable release `v1.10.2`.

Fulcio is Copyright The Sigstore Authors and is licensed under the Apache
License 2.0. Source and license:

- <https://github.com/sigstore/fulcio/tree/v1.10.2>
- <https://github.com/sigstore/fulcio/blob/v1.10.2/LICENSE>

No Fulcio source is copied into TruePanel. The dependency is isolated behind
the TruePanel-owned JSON receipt emitted by this directory and is used only in
CI and deterministic development verification, never at runtime on a NAS.
