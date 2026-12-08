# TruePanel Documentation

This directory is the operating manual for the current TruePanel platform.

## Start here

- [Mission Control and reliability](MISSION_CONTROL.md) for the cockpit, Preflight, Health Intelligence, Pathfinder, Lifeline, ORACLE, AEGIS, mobile behavior, and access boundaries
- [Cargo Bay](CARGO_BAY.md) for recent Sonarr/Radarr imports, live queue state, current-file resolution, Pilot/Flight Engineer presentation, and evidence-backed independent backup status
- [Loadmaster](LOADMASTER.md) for plug-in-and-press USB drive sync: rules, safety, front panel, Mission Control and setup
- [AEGIS Black Box calibration corpus](AEGIS_BLACK_BOX_CORPUS.md) for versioned privacy-safe replay evidence and calibration limits
- [AEGIS field-evidence gate](AEGIS_FIELD_EVIDENCE_GATE.md) for opt-in admission, uncertainty bounds, and promotion holds
- [AEGIS Airworthiness](AEGIS_AIRWORTHINESS.md) for the time-bounded acceptance envelope, passive platform witness, requalification, independent approval, staged-byte witness, signatures, and manual final-handoff boundary
- [Modules](MODULES.md) for choosing which features are installed: tiers, presets, what each module adds, and the `truepanel modules` commands
- [Installation](INSTALLATION.md) for compatibility checks, native deployment, service activation, configuration, and removal
- [Upgrade and rollback](UPGRADING.md) for guarded staging, promotion, verification, cleanup, repair, and recovery
- [1.4.0 release notes](RELEASE_1.4.0.md) for what is in the current stable release
- [CLI reference](CLI.md) for diagnostics, lifecycle, simulation, plugins, hardware, and laboratory commands
- [Hardware support](HARDWARE.md) for verified controllers, ports, command maps, and safety boundaries

## Operations and recovery

- [Clean-install validation](CLEAN_INSTALL_VALIDATION.md)
- [Clean-install Run 3 results](CLEAN_INSTALL_RUN3_RESULTS.md)
- [Historical telemetry](HISTORICAL_TELEMETRY.md)
- [Project AEGIS](PROJECT_AEGIS.md) for the accepted correlation layer, Recovery Coverage Matrix, experiment evidence, and remaining deployment gates
- [AEGIS Prior-Art Field Report](AEGIS_PRIOR_ART_FIELD_REPORT.md) for ecosystem comparisons, licensing decisions, the declarative policy adaptation, and calibration evidence
- [AEGIS witness crash recovery](AEGIS_TRANSPARENCY_WITNESS_CRASH_RECOVERY.md) for durable checkpoint ordering, replay-safe signatures, deterministic power-loss injection, and production limitations
- [AEGIS isolated SQLite witness recovery](AEGIS_TRANSPARENCY_WITNESS_SQLITE_RECOVERY.md) for two-store checkpoint agreement, abrupt-process recovery, backend conformance, and the remaining physical power-loss gate
- [AEGIS anchored witness storage-fault corpus](AEGIS_TRANSPARENCY_WITNESS_STORAGE_FAULTS.md) for external recovery anchoring, deterministic database-image damage, joint-rollback rejection, and the remaining physical power-cut gate
- [AEGIS custodian-root rotation](AEGIS_TRANSPARENCY_WITNESS_ANCHOR_ROTATION.md) for dual-threshold N-to-N+1 trust continuity, offline-key replacement, rollback rejection, and the remaining human ceremony gate
- [AEGIS threshold recovery-anchor custody](AEGIS_TRANSPARENCY_WITNESS_ANCHOR_CUSTODY.md) for purpose-bound 2-of-2 offline custody, exact anchor-subject binding, threshold-downgrade rejection, and the remaining operator/power-cut gates
- [AEGIS TAP 4 publication consensus](AEGIS_TAP4_PUBLICATION_CONSENSUS.md) for independently rooted 2-of-3 target agreement, failure tolerance, provenance, and the remaining governed-endpoint gate
- [AEGIS endpoint partition and freeze policy](AEGIS_ENDPOINT_PARTITION_POLICY.md) for governed endpoint identity, fixed-time freshness, split/freeze correlation, and deterministic partition rehearsal
- [AEGIS endpoint identity witness](AEGIS_ENDPOINT_IDENTITY_WITNESS.md) for operator signatures, endpoint-scoped RFC 9525 certificate roots, RFC 3161 proof-of-existence, and deterministic identity-fault correlation
- [AEGIS staging commissioning dossier](AEGIS_STAGING_COMMISSIONING_DOSSIER.md) for signed import-only CT, revocation, replay, and timestamp appraisal without operational authority
- [AEGIS portable evidence consensus](AEGIS_PORTABLE_EVIDENCE_CONSENSUS.md) for DSSE/in-toto export and implementation-diverse offline policy agreement
- [AEGIS external DSSE conformance](AEGIS_EXTERNAL_DSSE_CONFORMANCE.md) for pinned third-oracle verification, negative-corpus evidence, and fail-closed three-oracle agreement
- [AEGIS temperature calibration admission](AEGIS_TEMPERATURE_CALIBRATION_ADMISSION.md) for label-bound, signed, import-only field evidence admission
- [AEGIS read-only temperature field checkride](AEGIS_TEMPERATURE_FIELD_CHECKRIDE.md) for the authenticated, sanitized replay boundary and prior-art decisions
- [Project HoloDeck](HOLODECK.md) for the hardware-isolated Digital Twin, fault injection, Black Box replay, invariant checks, and Incident Compiler
- [Project HANGAR](PROJECT_HANGAR.md) for the canonical experiment registry, generated status views, evidence contracts, and contributor workflow
- [Flight Director Prior-Art Field Report](FLIGHT_DIRECTOR_PRIOR_ART.md) for NAS comparisons, adopted semantics, licensing, and rejected routes

Project Pathfinder and Lifeline are documented in the [Mission Control guide](MISSION_CONTROL.md) because their primary contract is operator-facing guided recovery.

## Platform design

- [Architecture](ARCHITECTURE.md)
- [Philosophy](PHILOSOPHY.md)
- [Plugin API](PLUGIN_API.md)
- [Roadmap](ROADMAP.md)

## Front-panel and hardware research

- [Project Stargate](STARGATE.md)
- [A125 protocol](A125_PROTOCOL.md)
- [Discovery record](STARGATE_DISCOVERIES.md)
- [Stargate development tools](../development/tools/README.md)

## Project stewardship

- [Development guide](DEVELOPMENT.md)
- [Project history](HISTORY.md)
- [Release process](RELEASE.md)
- [Changelog](../CHANGELOG.md)
- [Security policy](../SECURITY.md)
- [Contributing](../CONTRIBUTING.md)
- [Code of conduct](../CODE_OF_CONDUCT.md)

## Documentation contract

User-visible work is not complete until the relevant documentation is updated.

Documentation must:

- distinguish stable, development, experimental, and hardware-commissioning state;
- preserve read-only and control-authority boundaries;
- provide an actionable recovery path for detected faults;
- state what evidence remains unproven;
- keep installation, upgrade, rollback, and uninstall procedures consistent;
- preserve phone usability as an explicit Mission Control constraint;
- retain license and provenance information for adopted external work.

Git history is the archive for retired implementations. The current tree is intentionally limited to production code, tests, durable documentation, and reproducible laboratory source.
