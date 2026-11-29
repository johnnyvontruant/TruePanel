"""Project AEGIS reliability intelligence.

AEGIS is an additive, read-only layer over TruePanel's existing detectors,
ORACLE outlooks, Pathfinder recovery contracts, and HoloDeck rehearsals.
"""

from .acceptance import (
    ACCEPTANCE_SCHEMA,
    TRUST_POLICY_SCHEMA,
    acceptance_statement,
    evaluate_acceptance_receipt,
    semantic_sha256,
)
from .assurance import (
    coverage_contract_sha256,
    evaluate_airworthiness,
    load_assurance_envelope,
    validate_repository_evidence,
)
from .attestations import (
    collect_recovery_attestations,
    issue_recovery_attestation,
    reconcile_recovery_attestations,
    validate_recovery_attestation,
)
from .checkride import (
    compose_storage_checkride,
    evaluate_pre_service_clearance,
    run_storage_recovery_rehearsals,
)
from .consequences import correlate_consequences
from .correlation import correlate_incident
from .coverage import coverage_matrix, validate_recovery_coverage
from .evidence_gate import (
    EvidencePromotionPolicy,
    evaluate_evidence_gate,
    validate_field_manifest,
    wilson_interval,
)
from .final_handoff import (
    confirmation_contract_sha256,
    evaluate_final_handoff,
    issue_final_handoff_seal,
)
from .flight_director import run_flight_director_proof
from .passive_providers import (
    TrueNASProtectionEvidenceProvider,
    TrueNASReadOnlyQueryClient,
    TrueNASReplacementInventoryProvider,
    issue_restore_verification_receipt,
)
from .passive_runtime import (
    BoundedTrueNASQueryCache,
    GovernedPassiveEvidenceRuntime,
    GovernedRestoreReceiptStore,
    TrueNASRoleVerifier,
)
from .passive_websocket import (
    GovernedAPIKeyFile,
    GovernedTLSCAFile,
    TrueNASWebSocketReadOnlyClient,
)
from .platform_witness import (
    bind_platform_witness,
    issue_platform_witness,
    normalize_truenas_version,
    validate_platform_witness,
)
from .policy import (
    DEFAULT_CORRELATION_POLICY,
    CorrelationPolicy,
    DeclarativeCorrelationPolicy,
    HypothesisRule,
    validate_correlation_policy,
)
from .promotion_gate import (
    build_promotion_request,
    build_witnessed_promotion_request,
    evaluate_manual_promotion,
)
from .rehearsal import rehearse_recovery_paths
from .recovery_root_publication_quorum import (
    build_publication_statement,
    evaluate_publication_quorum,
)
from .reliability import AegisReliabilityEngine
from .requalification import (
    classify_platform_transition,
    envelope_sha256,
    evaluate_successor_envelope,
    renewal_contract_sha256,
    renewal_guidance,
)
from .review_ceremony import (
    REVIEW_BUNDLE_SCHEMA,
    assemble_acceptance_receipt,
    build_review_bundle,
    validate_review_bundle,
)
from .rfc4998_authenticated_custody import (
    build_custody_statement,
    evaluate_authenticated_custody,
)
from .rfc4998_timestamped_custody import evaluate_timestamped_custody
from .rfc4998_transparent_custody import evaluate_transparent_custody
from .ssh_verifier import (
    DEFAULT_NAMESPACE,
    OpenSshSignatureVerifier,
    validate_allowed_signers_roster,
)
from .stage_witness import witness_validated_stage
from .temperature_authenticated_acceptance import (
    build_temperature_acceptance_statement,
    evaluate_authenticated_temperature_acceptance,
)
from .temperature_authenticated_label_join import (
    build_temperature_authenticated_label_join_statement,
    evaluate_temperature_authenticated_label_join,
    export_temperature_authenticated_label_join_statement,
    pending_temperature_authenticated_label_join,
)
from .temperature_blinded_cohort_manifest import (
    build_temperature_blinded_cohort_plan,
    freeze_temperature_blinded_cohort_manifest,
    pending_temperature_blinded_cohort_manifest,
    validate_temperature_blinded_cohort_manifest,
    validate_temperature_blinded_cohort_plan,
)
from .temperature_calibration_admission import (
    evaluate_temperature_calibration_admission,
    export_temperature_calibration_admission_statement,
    pending_temperature_calibration_admission,
)
from .temperature_calibration_assessment import (
    assess_temperature_calibration_corpus,
    pending_temperature_calibration_assessment,
)
from .temperature_calibration_corpus import (
    import_temperature_calibration_case,
    pending_temperature_calibration_corpus_import,
)
from .temperature_calibration_decision import (
    build_temperature_calibration_decision_statement,
    evaluate_temperature_calibration_decision,
    export_temperature_calibration_decision_statement,
    pending_temperature_calibration_decision,
)
from .temperature_coverage import (
    build_temperature_coverage_candidate,
    rehearse_temperature_coverage,
    temperature_guidance_for_snapshot,
    validate_temperature_coverage_candidate,
    verify_temperature_coverage,
)
from .temperature_coverage_appraisal import (
    PINNED_SUBJECTS as TEMPERATURE_COVERAGE_APPRAISAL_SUBJECTS,
)
from .temperature_coverage_appraisal import (
    appraise_temperature_coverage,
    temperature_coverage_implementation_sha256,
)
from .temperature_detector_result import (
    build_temperature_detector_result,
    export_temperature_detector_result,
)
from .temperature_detector_result_binding import (
    evaluate_temperature_detector_result_binding,
    export_temperature_detector_result_binding_statement,
    pending_temperature_detector_result_binding,
)
from .temperature_development_acceptance import (
    evaluate_temperature_development_acceptance,
    prepare_temperature_development_acceptance,
)
from .temperature_field_checkride import (
    evaluate_temperature_field_checkride,
    pending_temperature_field_checkride,
)
from .temperature_field_checkride_plan import (
    assemble_temperature_field_checkride_plan,
    expected_temperature_field_checkride_contract,
    pending_temperature_field_checkride_plan,
)
from .temperature_field_review_receipt import (
    build_temperature_field_review_statement,
    evaluate_temperature_field_review_receipt,
    export_temperature_field_review_kit,
    pending_temperature_field_review_receipt,
)
from .temperature_intake_bound_detector_result import (
    build_temperature_intake_bound_detector_result,
    export_temperature_intake_bound_detector_result,
    export_temperature_long_window_intake_receipt,
    pending_temperature_intake_bound_detector_result,
)
from .temperature_long_window_intake import (
    evaluate_temperature_long_window_intake,
    pending_temperature_long_window_intake,
)
from .temperature_recording_intake import (
    evaluate_temperature_recording_intake,
    pending_temperature_recording_intake,
)
from .temperature_score_review import (
    pending_temperature_score_review,
    review_temperature_authenticated_score,
)
from .temperature_signing_kit import (
    export_temperature_signing_kit,
    verify_temperature_signing_return,
)
from .temperature_statistical_calibration_contract import (
    build_temperature_statistical_calibration_contract,
    pending_temperature_statistical_calibration_contract,
    validate_temperature_statistical_calibration_contract,
)
from .transparency_monitor_quorum import evaluate_monitor_quorum
from .transparency_witness_anchor_custody import (
    CUSTODIAN_IDS as TRANSPARENCY_WITNESS_ANCHOR_CUSTODIAN_IDS,
)
from .transparency_witness_anchor_custody import (
    NAMESPACE as TRANSPARENCY_WITNESS_ANCHOR_CUSTODY_NAMESPACE,
)
from .transparency_witness_anchor_custody import (
    build_anchor_custody_statement,
    evaluate_threshold_anchor_custody,
)
from .transparency_witness_anchor_rotation import (
    build_custodian_root,
    build_rotation_statement,
    evaluate_custodian_root_rotation,
)
from .transparency_witness_continuity import evaluate_witness_continuity
from .transparency_witness_crash_recovery import WitnessDurableStateStore
from .transparency_witness_custodian_recovery import (
    build_compromise_recovery_statement,
    evaluate_custodian_compromise_recovery,
)
from .transparency_witness_sqlite_recovery import (
    SQLiteWitnessDurableStateStore,
    evaluate_isolated_witness_stores,
)
from .transparency_witness_storage_faults import (
    ANCHOR_SCHEMA as TRANSPARENCY_WITNESS_RECOVERY_ANCHOR_SCHEMA,
)
from .transparency_witness_storage_faults import (
    SCHEMA as TRANSPARENCY_WITNESS_STORAGE_FAULT_SCHEMA,
)
from .transparency_witness_storage_faults import (
    STATUS_HOLD as TRANSPARENCY_WITNESS_STORAGE_FAULT_HOLD,
)
from .transparency_witness_storage_faults import (
    STATUS_REHEARSED as TRANSPARENCY_WITNESS_STORAGE_FAULT_REHEARSED,
)
from .transparency_witness_storage_faults import (
    create_recovery_anchor,
    evaluate_anchored_witness_recovery,
)

__all__ = [
    "ACCEPTANCE_SCHEMA",
    "AegisReliabilityEngine",
    "build_temperature_acceptance_statement",
    "build_temperature_authenticated_label_join_statement",
    "build_temperature_blinded_cohort_plan",
    "evaluate_authenticated_temperature_acceptance",
    "evaluate_temperature_authenticated_label_join",
    "evaluate_temperature_development_acceptance",
    "evaluate_temperature_field_checkride",
    "assemble_temperature_field_checkride_plan",
    "expected_temperature_field_checkride_contract",
    "evaluate_temperature_field_review_receipt",
    "evaluate_temperature_calibration_admission",
    "evaluate_temperature_calibration_decision",
    "evaluate_temperature_recording_intake",
    "evaluate_temperature_long_window_intake",
    "freeze_temperature_blinded_cohort_manifest",
    "build_temperature_intake_bound_detector_result",
    "export_temperature_intake_bound_detector_result",
    "export_temperature_authenticated_label_join_statement",
    "export_temperature_long_window_intake_receipt",
    "pending_temperature_intake_bound_detector_result",
    "pending_temperature_authenticated_label_join",
    "pending_temperature_blinded_cohort_manifest",
    "build_temperature_field_review_statement",
    "export_temperature_field_review_kit",
    "pending_temperature_field_checkride",
    "pending_temperature_field_checkride_plan",
    "pending_temperature_field_review_receipt",
    "export_temperature_calibration_admission_statement",
    "pending_temperature_calibration_admission",
    "import_temperature_calibration_case",
    "pending_temperature_calibration_corpus_import",
    "assess_temperature_calibration_corpus",
    "pending_temperature_calibration_assessment",
    "build_temperature_detector_result",
    "export_temperature_detector_result",
    "evaluate_temperature_detector_result_binding",
    "export_temperature_detector_result_binding_statement",
    "pending_temperature_detector_result_binding",
    "pending_temperature_long_window_intake",
    "pending_temperature_recording_intake",
    "prepare_temperature_development_acceptance",
    "export_temperature_signing_kit",
    "verify_temperature_signing_return",
    "build_temperature_statistical_calibration_contract",
    "pending_temperature_statistical_calibration_contract",
    "validate_temperature_statistical_calibration_contract",
    "validate_temperature_blinded_cohort_manifest",
    "validate_temperature_blinded_cohort_plan",
    "BoundedTrueNASQueryCache",
    "CorrelationPolicy",
    "DEFAULT_CORRELATION_POLICY",
    "DeclarativeCorrelationPolicy",
    "EvidencePromotionPolicy",
    "GovernedAPIKeyFile",
    "GovernedTLSCAFile",
    "HypothesisRule",
    "GovernedPassiveEvidenceRuntime",
    "GovernedRestoreReceiptStore",
    "TrueNASProtectionEvidenceProvider",
    "TrueNASReadOnlyQueryClient",
    "TrueNASReplacementInventoryProvider",
    "TrueNASRoleVerifier",
    "TrueNASWebSocketReadOnlyClient",
    "TRUST_POLICY_SCHEMA",
    "acceptance_statement",
    "bind_platform_witness",
    "build_promotion_request",
    "build_witnessed_promotion_request",
    "build_custody_statement",
    "compose_storage_checkride",
    "collect_recovery_attestations",
    "classify_platform_transition",
    "coverage_contract_sha256",
    "evaluate_airworthiness",
    "evaluate_acceptance_receipt",
    "evaluate_pre_service_clearance",
    "evaluate_manual_promotion",
    "evaluate_authenticated_custody",
    "evaluate_timestamped_custody",
    "evaluate_transparent_custody",
    "evaluate_monitor_quorum",
    "evaluate_witness_continuity",
    "WitnessDurableStateStore",
    "SQLiteWitnessDurableStateStore",
    "evaluate_isolated_witness_stores",
    "TRANSPARENCY_WITNESS_RECOVERY_ANCHOR_SCHEMA",
    "TRANSPARENCY_WITNESS_STORAGE_FAULT_SCHEMA",
    "TRANSPARENCY_WITNESS_STORAGE_FAULT_HOLD",
    "TRANSPARENCY_WITNESS_STORAGE_FAULT_REHEARSED",
    "create_recovery_anchor",
    "evaluate_anchored_witness_recovery",
    "TRANSPARENCY_WITNESS_ANCHOR_CUSTODIAN_IDS",
    "TRANSPARENCY_WITNESS_ANCHOR_CUSTODY_NAMESPACE",
    "build_anchor_custody_statement",
    "build_custodian_root",
    "build_compromise_recovery_statement",
    "build_publication_statement",
    "build_rotation_statement",
    "evaluate_threshold_anchor_custody",
    "evaluate_custodian_root_rotation",
    "evaluate_custodian_compromise_recovery",
    "evaluate_publication_quorum",
    "evaluate_final_handoff",
    "evaluate_successor_envelope",
    "envelope_sha256",
    "issue_recovery_attestation",
    "issue_final_handoff_seal",
    "issue_restore_verification_receipt",
    "issue_platform_witness",
    "load_assurance_envelope",
    "normalize_truenas_version",
    "correlate_incident",
    "correlate_consequences",
    "coverage_matrix",
    "evaluate_evidence_gate",
    "rehearse_recovery_paths",
    "renewal_contract_sha256",
    "renewal_guidance",
    "run_flight_director_proof",
    "run_storage_recovery_rehearsals",
    "semantic_sha256",
    "confirmation_contract_sha256",
    "reconcile_recovery_attestations",
    "validate_recovery_coverage",
    "validate_correlation_policy",
    "validate_field_manifest",
    "validate_recovery_attestation",
    "validate_repository_evidence",
    "validate_platform_witness",
    "witness_validated_stage",
    "DEFAULT_NAMESPACE",
    "OpenSshSignatureVerifier",
    "REVIEW_BUNDLE_SCHEMA",
    "assemble_acceptance_receipt",
    "build_review_bundle",
    "validate_allowed_signers_roster",
    "validate_review_bundle",
    "wilson_interval",
    "build_temperature_coverage_candidate",
    "rehearse_temperature_coverage",
    "temperature_guidance_for_snapshot",
    "validate_temperature_coverage_candidate",
    "verify_temperature_coverage",
    "TEMPERATURE_COVERAGE_APPRAISAL_SUBJECTS",
    "appraise_temperature_coverage",
    "temperature_coverage_implementation_sha256",
    "pending_temperature_score_review",
    "pending_temperature_calibration_decision",
    "build_temperature_calibration_decision_statement",
    "export_temperature_calibration_decision_statement",
    "review_temperature_authenticated_score",
]
