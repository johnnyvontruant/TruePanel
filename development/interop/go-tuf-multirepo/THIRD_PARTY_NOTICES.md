# Development-only dependency notice

This oracle uses `github.com/theupdateframework/go-tuf/v2` version 2.4.2,
including its public `metadata/multirepo` TAP 4 API. go-tuf is Copyright The
Update Framework Authors and licensed under Apache License 2.0. No upstream
source or test simulator is copied.

Source: https://github.com/theupdateframework/go-tuf/tree/v2.4.2
TAP 4 implementation: https://github.com/theupdateframework/go-tuf/blob/v2.4.2/metadata/multirepo/multirepo.go
License: https://github.com/theupdateframework/go-tuf/blob/v2.4.2/LICENSE

The dependency is confined to `development/interop` and CI. It is not part of
the TruePanel wheel or runtime dependency graph.
