#!/usr/bin/env python3
"""Exercise an installed TruePanel wheel outside its source checkout."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path


def run(command: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            f"installed-wheel command failed ({error.returncode})\n"
            f"stdout:\n{error.stdout}\nstderr:\n{error.stderr}"
        ) from error


def main() -> int:
    executable = Path(sys.executable).with_name("truepanel")
    if not executable.is_file():
        raise RuntimeError(f"installed truepanel command is missing: {executable}")

    with tempfile.TemporaryDirectory(prefix="truepanel-wheel-smoke-") as directory:
        outside = Path(directory)
        import_check = run(
            [
                sys.executable,
                "-I",
                "-c",
                (
                    "import pathlib, truepanel, truepanel.cli; "
                    "path = pathlib.Path(truepanel.__file__).resolve(); "
                    "assert 'site-packages' in str(path), path; "
                    "import sys; "
                    "assert 'truepanel.holodeck.host_agent' not in sys.modules; "
                    "assert 'truepanel.holodeck.runner' not in sys.modules; "
                    "print(path)"
                ),
            ],
            cwd=outside,
        )
        assert "site-packages" in import_check.stdout

        corpus_check = run(
            [
                sys.executable,
                "-I",
                "-c",
                (
                    "from truepanel.holodeck.aegis_corpus import "
                    "run_black_box_corpus; "
                    "report = run_black_box_corpus(); "
                    "assert report['corpus_size'] == 6; "
                    "assert report['confusion_matrix']['false_positive'] == 0; "
                    "from truepanel.aegis.evidence_gate import "
                    "builtin_lab_evidence_status; "
                    "gate = builtin_lab_evidence_status(); "
                    "assert gate['stage'] == 'lab_calibrated'; "
                    "assert gate['production_validated'] is False"
                ),
            ],
            cwd=outside,
        )
        assert corpus_check.returncode == 0

        hangar_flight_check = run(
            [
                sys.executable,
                "-I",
                "-c",
                (
                    "from truepanel.hangar import load_registry, validate_registry; "
                    "registry = load_registry(); "
                    "assert validate_registry(registry) == (); "
                    "assert len(registry['experiments']) == 95; "
                    "checkride = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0015'); "
                    "assert checkride['state'] == 'IN_PROGRESS'; "
                    "ground_truth = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0017'); "
                    "assert ground_truth['state'] == 'COMPLETED'; "
                    "passive = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0018'); "
                    "assert passive['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_passive_providers import "
                    "run_passive_provider_rehearsal; "
                    "passive_proof = run_passive_provider_rehearsal(); "
                    "assert passive_proof['measurements']['negative_holds'] == 3; "
                    "assert passive_proof['measurements']['unsafe_false_ready'] == 0; "
                    "from truepanel.holodeck.aegis_passive_runtime import "
                    "run_passive_runtime_rehearsal; "
                    "runtime_proof = run_passive_runtime_rehearsal(); "
                    "assert runtime_proof['measurements']['negative_holds'] == 4; "
                    "assert runtime_proof['measurements']['unsafe_false_ready'] == 0; "
                    "assert runtime_proof['measurements']['delegate_calls_after_second_observation'] == 3; "
                    "runtime = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0019'); "
                    "assert runtime['state'] == 'COMPLETED'; "
                    "consequences = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0020'); "
                    "assert consequences['state'] == 'COMPLETED'; "
                    "stable_identity = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0021'); "
                    "assert stable_identity['state'] == 'COMPLETED'; "
                    "blind_spot = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0022'); "
                    "assert blind_spot['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_blind_spot import "
                    "run_temperature_blind_spot_checkride; "
                    "blind_spot_proof = run_temperature_blind_spot_checkride(); "
                    "assert blind_spot_proof['measurements']['false_overheating_claims'] == 0; "
                    "assert blind_spot_proof['measurements']['cross_drive_false_correlations'] == 0; "
                    "appraisal = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0023'); "
                    "assert appraisal['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_coverage_appraisal import "
                    "run_temperature_coverage_appraisal_checkride; "
                    "appraisal_proof = run_temperature_coverage_appraisal_checkride(); "
                    "assert appraisal_proof['measurements']['review_ready_count'] == 1; "
                    "assert appraisal_proof['measurements']['unsafe_ready_count'] == 0; "
                    "acceptance = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0024'); "
                    "assert acceptance['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_development_acceptance import "
                    "run_temperature_development_acceptance_checkride; "
                    "acceptance_proof = run_temperature_development_acceptance_checkride(); "
                    "assert acceptance_proof['measurements']['development_accepted_count'] == 1; "
                    "assert acceptance_proof['measurements']['runtime_acceptances'] == 0; "
                    "authenticated = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0026'); "
                    "assert authenticated['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_authenticated_acceptance import "
                    "run_temperature_authenticated_acceptance_checkride; "
                    "authenticated_proof = run_temperature_authenticated_acceptance_checkride(); "
                    "assert authenticated_proof['measurements']['authenticated_development_acceptance_count'] == 1; "
                    "assert authenticated_proof['measurements']['fixture_private_keys_retained'] == 0; "
                    "assert authenticated_proof['measurements']['runtime_acceptances'] == 0; "
                    "signing_kit = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0027'); "
                    "assert signing_kit['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_signing_kit import "
                    "run_temperature_signing_kit_checkride; "
                    "kit_proof = run_temperature_signing_kit_checkride(); "
                    "assert kit_proof['measurements']['signing_ready_count'] == 1; "
                    "assert kit_proof['measurements']['hold_count'] == 10; "
                    "assert kit_proof['measurements']['private_key_inputs_accepted'] == 0; "
                    "assert kit_proof['measurements']['signer_invocations_by_truepanel'] == 0; "
                    "field_checkride = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0028'); "
                    "assert field_checkride['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_field_checkride import "
                    "run_temperature_field_checkride; "
                    "field_proof = run_temperature_field_checkride(); "
                    "assert field_proof['measurements']['simulation_rehearsal_passed_count'] == 1; "
                    "assert field_proof['measurements']['field_observation_review_ready_count'] == 1; "
                    "assert field_proof['measurements']['false_field_validation_count'] == 0; "
                    "recording_intake = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0029'); "
                    "assert recording_intake['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_recording_intake import "
                    "run_temperature_recording_intake_checkride; "
                    "intake_proof = run_temperature_recording_intake_checkride(); "
                    "assert intake_proof['measurements']['simulation_rehearsal_passed_count'] == 1; "
                    "assert intake_proof['measurements']['field_observation_review_ready_count'] == 1; "
                    "assert intake_proof['measurements']['unsafe_ready_count'] == 0; "
                    "assert intake_proof['measurements']['capture_operations'] == 0; "
                    "field_review = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0030'); "
                    "assert field_review['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_field_review_receipt import "
                    "run_temperature_field_review_receipt_checkride; "
                    "review_proof = run_temperature_field_review_receipt_checkride(); "
                    "assert review_proof['measurements']['signing_ready_count'] == 1; "
                    "assert review_proof['measurements']['field_review_accepted_count'] == 2; "
                    "assert review_proof['measurements']['unsafe_ready_count'] == 0; "
                    "assert review_proof['measurements']['signer_invocations_by_truepanel'] == 0; "
                    "calibration_admission = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0031'); "
                    "assert calibration_admission['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_calibration_admission import "
                    "run_temperature_calibration_admission_checkride; "
                    "admission_proof = run_temperature_calibration_admission_checkride(); "
                    "assert admission_proof['measurements']['signing_ready_count'] == 1; "
                    "assert admission_proof['measurements']['admitted_count'] == 2; "
                    "assert admission_proof['measurements']['corpus_writes'] == 0; "
                    "assert admission_proof['measurements']['unsafe_ready_count'] == 0; "
                    "calibration_corpus = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0032'); "
                    "assert calibration_corpus['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_calibration_corpus import "
                    "run_temperature_calibration_corpus_checkride; "
                    "corpus_proof = run_temperature_calibration_corpus_checkride(); "
                    "assert corpus_proof['measurements']['imported_count'] == 1; "
                    "assert corpus_proof['measurements']['hold_count'] == 8; "
                    "assert corpus_proof['measurements']['committed_case_directories'] == 1; "
                    "assert corpus_proof['measurements']['field_validations'] == 0; "
                    "calibration_assessment = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0033'); "
                    "assert calibration_assessment['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_calibration_assessment import "
                    "run_temperature_calibration_assessment_checkride; "
                    "assessment_proof = run_temperature_calibration_assessment_checkride(); "
                    "assert assessment_proof['measurements']['review_ready_count'] == 1; "
                    "assert assessment_proof['measurements']['hold_count'] == 8; "
                    "assert assessment_proof['measurements']['authenticated_cases_in_ready_corpus'] == 4; "
                    "assert assessment_proof['measurements']['field_validations'] == 0; "
                    "detector_binding = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0034'); "
                    "assert detector_binding['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_detector_result_binding import "
                    "run_temperature_detector_result_binding_checkride; "
                    "binding_proof = run_temperature_detector_result_binding_checkride(); "
                    "assert binding_proof['measurements']['result_bound_count'] == 1; "
                    "assert binding_proof['measurements']['hold_count'] == 9; "
                    "assert binding_proof['measurements']['detection_lead_samples'] == 27; "
                    "assert binding_proof['measurements']['unsafe_ready_count'] == 0; "
                    "long_window = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0035'); "
                    "assert long_window['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_long_window_intake import "
                    "run_temperature_long_window_intake_checkride; "
                    "long_window_proof = run_temperature_long_window_intake_checkride(); "
                    "assert long_window_proof['measurements']['accepted_count'] == 1; "
                    "assert long_window_proof['measurements']['hold_count'] == 9; "
                    "assert long_window_proof['measurements']['accepted_frame_count'] == 52; "
                    "assert long_window_proof['measurements']['unsafe_ready_count'] == 0; "
                    "intake_bound = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0036'); "
                    "assert intake_bound['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_intake_bound_detector_result import "
                    "run_temperature_intake_bound_detector_result_checkride; "
                    "intake_bound_proof = run_temperature_intake_bound_detector_result_checkride(); "
                    "assert intake_bound_proof['measurements']['ready_count'] == 1; "
                    "assert intake_bound_proof['measurements']['hold_count'] == 9; "
                    "assert intake_bound_proof['measurements']['correlation_lead_samples'] == 27; "
                    "assert intake_bound_proof['measurements']['intake_bypasses_accepted'] == 0; "
                    "statistical_contract = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0037'); "
                    "assert statistical_contract['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_statistical_calibration_contract import "
                    "run_temperature_statistical_calibration_contract_checkride; "
                    "statistical_proof = run_temperature_statistical_calibration_contract_checkride(); "
                    "assert statistical_proof['measurements']['predeclared_count'] == 1; "
                    "assert statistical_proof['measurements']['hold_count'] == 9; "
                    "assert statistical_proof['measurements']['minimum_cohort_cases'] == 440; "
                    "assert statistical_proof['measurements']['unsafe_ready_count'] == 0; "
                    "blinded_cohort = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0038'); "
                    "assert blinded_cohort['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_blinded_cohort_manifest import "
                    "run_temperature_blinded_cohort_manifest_checkride; "
                    "cohort_proof = run_temperature_blinded_cohort_manifest_checkride(); "
                    "assert cohort_proof['measurements']['frozen_count'] == 2; "
                    "assert cohort_proof['measurements']['hold_count'] == 10; "
                    "assert cohort_proof['measurements']['planned_case_count'] == 440; "
                    "assert cohort_proof['measurements']['order_independent_manifest_identity'] is True; "
                    "assert cohort_proof['measurements']['unsafe_ready_count'] == 0; "
                    "label_join = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0039'); "
                    "assert label_join['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_authenticated_label_join import "
                    "run_temperature_authenticated_label_join_checkride; "
                    "label_join_proof = run_temperature_authenticated_label_join_checkride(); "
                    "assert label_join_proof['measurements']['scored_count'] == 2; "
                    "assert label_join_proof['measurements']['passing_score_count'] == 1; "
                    "assert label_join_proof['measurements']['failing_score_sealed_count'] == 1; "
                    "assert label_join_proof['measurements']['repeat_scores_accepted'] == 0; "
                    "score_review = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0040'); "
                    "assert score_review['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_score_review import "
                    "run_temperature_score_review_checkride; "
                    "score_review_proof = run_temperature_score_review_checkride(); "
                    "assert score_review_proof['measurements']['reviewed_count'] == 2; "
                    "assert score_review_proof['measurements']['hold_count'] == 10; "
                    "assert score_review_proof['measurements']['passing_scores_reconstructed'] == 1; "
                    "assert score_review_proof['measurements']['failing_scores_reconstructed'] == 1; "
                    "assert score_review_proof['measurements']['score_registry_writes'] == 0; "
                    "decision = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0041'); "
                    "assert decision['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_calibration_decision import "
                    "run_temperature_calibration_decision_checkride; "
                    "decision_proof = run_temperature_calibration_decision_checkride(); "
                    "assert decision_proof['measurements']['passing_accepts'] == 1; "
                    "assert decision_proof['measurements']['passing_holds'] == 1; "
                    "assert decision_proof['measurements']['failing_holds'] == 1; "
                    "assert decision_proof['measurements']['failing_accepts'] == 0; "
                    "assert decision_proof['measurements']['unsafe_ready_count'] == 0; "
                    "dossier = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0042'); "
                    "assert dossier['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_calibration_candidate_dossier import "
                    "run_temperature_calibration_candidate_dossier_checkride; "
                    "dossier_proof = run_temperature_calibration_candidate_dossier_checkride(); "
                    "assert dossier_proof['measurements']['ready_count'] == 1; "
                    "assert dossier_proof['measurements']['hold_count'] == 7; "
                    "assert dossier_proof['measurements']['coverage_trusted'] == 8; "
                    "assert dossier_proof['measurements']['unsafe_ready_count'] == 0; "
                    "appraisal = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0043'); "
                    "assert appraisal['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_calibration_candidate_appraisal import "
                    "run_temperature_calibration_candidate_appraisal_checkride; "
                    "appraisal_proof = run_temperature_calibration_candidate_appraisal_checkride(); "
                    "assert appraisal_proof['measurements']['approved_for_manual_planning_count'] == 1; "
                    "assert appraisal_proof['measurements']['operator_hold_count'] == 1; "
                    "assert appraisal_proof['measurements']['hold_count'] == 8; "
                    "assert appraisal_proof['measurements']['field_checkride_authorizations'] == 0; "
                    "assert appraisal_proof['measurements']['unsafe_ready_count'] == 0; "
                    "plan = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0044'); "
                    "assert plan['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_field_checkride_plan import "
                    "run_temperature_field_checkride_plan_checkride; "
                    "plan_proof = run_temperature_field_checkride_plan_checkride(); "
                    "assert plan_proof['measurements']['plan_ready_count'] == 1; "
                    "assert plan_proof['measurements']['hold_count'] == 9; "
                    "assert plan_proof['measurements']['recordings_consumed'] == 0; "
                    "assert plan_proof['measurements']['captures_started'] == 0; "
                    "assert plan_proof['measurements']['battle_station_accesses'] == 0; "
                    "assert plan_proof['measurements']['unsafe_ready_count'] == 0; "
                    "confirmation = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0045'); "
                    "assert confirmation['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_field_checkride_confirmation import "
                    "run_temperature_field_checkride_confirmation_checkride; "
                    "confirmation_proof = run_temperature_field_checkride_confirmation_checkride(); "
                    "assert confirmation_proof['measurements']['recording_review_eligible_count'] == 1; "
                    "assert confirmation_proof['measurements']['operator_hold_count'] == 1; "
                    "assert confirmation_proof['measurements']['adversarial_hold_count'] == 8; "
                    "assert confirmation_proof['measurements']['recordings_consumed'] == 0; "
                    "assert confirmation_proof['measurements']['captures_started'] == 0; "
                    "assert confirmation_proof['measurements']['unsafe_ready_count'] == 0; "
                    "intake = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0046'); "
                    "assert intake['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_confirmed_recording_intake import "
                    "run_temperature_confirmed_recording_intake_checkride; "
                    "intake_proof = run_temperature_confirmed_recording_intake_checkride(); "
                    "assert intake_proof['measurements']['ready_count'] == 1; "
                    "assert intake_proof['measurements']['hold_count'] == 12; "
                    "assert intake_proof['measurements']['sample_count'] == 48; "
                    "assert intake_proof['measurements']['source_paths_retained'] == 0; "
                    "assert intake_proof['measurements']['recordings_captured'] == 0; "
                    "assert intake_proof['measurements']['recordings_replayed'] == 0; "
                    "assert intake_proof['measurements']['unsafe_ready_count'] == 0; "
                    "replay = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0047'); "
                    "assert replay['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_label_blind_passive_replay import "
                    "run_temperature_label_blind_passive_replay_checkride; "
                    "replay_proof = run_temperature_label_blind_passive_replay_checkride(); "
                    "assert replay_proof['measurements']['ready_count'] == 1; "
                    "assert replay_proof['measurements']['hold_count'] == 12; "
                    "assert replay_proof['measurements']['confidence'] == 0.95; "
                    "assert replay_proof['measurements']['lead_samples'] == 27; "
                    "assert replay_proof['measurements']['labels_revealed'] == 0; "
                    "assert replay_proof['measurements']['live_captures'] == 0; "
                    "assert replay_proof['measurements']['unsafe_ready_count'] == 0; "
                    "quorum = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0048'); "
                    "assert quorum['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_two_person_replay_review import "
                    "run_temperature_two_person_replay_review_checkride; "
                    "quorum_proof = run_temperature_two_person_replay_review_checkride(); "
                    "assert quorum_proof['measurements']['quorum_count'] == 1; "
                    "assert quorum_proof['measurements']['operator_hold_count'] == 1; "
                    "assert quorum_proof['measurements']['independent_reviewers'] == 2; "
                    "assert quorum_proof['measurements']['lead_samples'] == 27; "
                    "assert quorum_proof['measurements']['deployments'] == 0; "
                    "assert quorum_proof['measurements']['hardware_actions'] == 0; "
                    "roster = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0049'); "
                    "assert roster['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_governed_reviewer_roster import "
                    "run_temperature_governed_reviewer_roster_checkride; "
                    "roster_proof = run_temperature_governed_reviewer_roster_checkride(); "
                    "assert roster_proof['measurements']['active_count'] == 2; "
                    "assert roster_proof['measurements']['hold_count'] == 4; "
                    "assert roster_proof['measurements']['revoked_acceptances'] == 0; "
                    "assert roster_proof['measurements']['deployments'] == 0; "
                    "rotation = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0050'); "
                    "assert rotation['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_reviewer_root_rotation import "
                    "run_temperature_reviewer_root_rotation_checkride; "
                    "rotation_proof = run_temperature_reviewer_root_rotation_checkride(); "
                    "assert rotation_proof['measurements']['trusted_count'] == 2; "
                    "assert rotation_proof['measurements']['hold_count'] == 5; "
                    "assert rotation_proof['measurements']['unsigned_transition_acceptances'] == 0; "
                    "assert rotation_proof['measurements']['deployments'] == 0; "
                    "validity = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0051'); "
                    "assert validity['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_reviewer_signature_validity import "
                    "run_temperature_reviewer_signature_validity_checkride; "
                    "validity_proof = run_temperature_reviewer_signature_validity_checkride(); "
                    "assert validity_proof['measurements']['precompromise_valid_count'] == 1; "
                    "assert validity_proof['measurements']['compromised_hold_count'] == 2; "
                    "assert validity_proof['measurements']['untrusted_rotation_acceptances'] == 0; "
                    "assert validity_proof['measurements']['deployments'] == 0; "
                    "witness = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0052'); "
                    "assert witness['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_reviewer_timestamp_witness import "
                    "run_temperature_reviewer_timestamp_witness_checkride; "
                    "witness_proof = run_temperature_reviewer_timestamp_witness_checkride(); "
                    "assert witness_proof['measurements']['precompromise_valid_count'] == 1; "
                    "assert witness_proof['measurements']['postcompromise_hold_count'] == 1; "
                    "assert witness_proof['measurements']['tampered_token_acceptances'] == 0; "
                    "assert witness_proof['measurements']['delayed_witness_acceptances'] == 0; "
                    "assert witness_proof['measurements']['deployments'] == 0; "
                    "trust = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0053'); "
                    "assert trust['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_timestamp_trust_bundle import "
                    "run_temperature_timestamp_trust_bundle_checkride; "
                    "trust_proof = run_temperature_timestamp_trust_bundle_checkride(); "
                    "assert trust_proof['measurements']['trusted_thresholds'] == 1; "
                    "assert trust_proof['measurements']['duplicate_operator_acceptances'] == 0; "
                    "assert trust_proof['measurements']['deployments'] == 0; "
                    "rotation = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0054'); "
                    "assert rotation['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_timestamp_trust_rotation import "
                    "run_temperature_timestamp_trust_rotation_checkride; "
                    "rotation_proof = run_temperature_timestamp_trust_rotation_checkride(); "
                    "assert rotation_proof['measurements']['trusted_rotations'] == 1; "
                    "assert rotation_proof['measurements']['revocation_objects_archived'] == 2; "
                    "assert rotation_proof['measurements']['deployments'] == 0; "
                    "archive = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0055'); "
                    "assert archive['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_revocation_evidence_package import "
                    "run_temperature_revocation_evidence_package_checkride; "
                    "archive_proof = run_temperature_revocation_evidence_package_checkride(); "
                    "assert archive_proof['measurements']['trusted_packages'] == 1; "
                    "assert archive_proof['measurements']['serial_bindings_verified'] == 1; "
                    "assert archive_proof['measurements']['revoked_certificate_acceptances'] == 0; "
                    "assert archive_proof['measurements']['deployments'] == 0; "
                    "ocsp = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0056'); "
                    "assert ocsp['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_ocsp_evidence_package import "
                    "run_temperature_ocsp_evidence_package_checkride; "
                    "ocsp_proof = run_temperature_ocsp_evidence_package_checkride(); "
                    "assert ocsp_proof['measurements']['trusted_packages'] == 1; "
                    "assert ocsp_proof['measurements']['authorized_responders_verified'] == 1; "
                    "assert ocsp_proof['measurements']['unauthorized_responder_acceptances'] == 0; "
                    "assert ocsp_proof['measurements']['deployments'] == 0; "
                    "renewal = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0057'); "
                    "assert renewal['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_revocation_archive_renewal import "
                    "run_temperature_revocation_archive_renewal_checkride; "
                    "renewal_proof = run_temperature_revocation_archive_renewal_checkride(); "
                    "assert renewal_proof['measurements']['trusted_renewals'] == 1; "
                    "assert renewal_proof['measurements']['crl_and_ocsp_packages_reverified'] == 2; "
                    "assert renewal_proof['measurements']['late_renewal_acceptances'] == 0; "
                    "assert renewal_proof['measurements']['deployments'] == 0; "
                    "hash_tree = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0058'); "
                    "assert hash_tree['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_revocation_hash_tree_renewal import "
                    "run_temperature_revocation_hash_tree_renewal_checkride; "
                    "hash_tree_proof = run_temperature_revocation_hash_tree_renewal_checkride(); "
                    "assert hash_tree_proof['measurements']['trusted_renewals'] == 1; "
                    "assert hash_tree_proof['measurements']['archive_objects_rehashed'] == 11; "
                    "assert hash_tree_proof['measurements']['digest_downgrade_acceptances'] == 0; "
                    "assert hash_tree_proof['measurements']['deployments'] == 0; "
                    "interop = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0059'); "
                    "assert interop['state'] == 'COMPLETED'; "
                    "from truepanel.holodeck.aegis_temperature_rfc4998_interop_fixture import "
                    "run_temperature_rfc4998_interop_checkride; "
                    "interop_proof = run_temperature_rfc4998_interop_checkride(); "
                    "assert interop_proof['measurements']['self_verified_fixtures'] == 1; "
                    "assert interop_proof['measurements']['external_validation_ready'] == 1; "
                    "assert interop_proof['measurements']['external_validations_completed'] == 0; "
                    "assert interop_proof['measurements']['malformed_der_acceptances'] == 0; "
                    "assert interop_proof['measurements']['deployments'] == 0; "
                    "oracle = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0060'); "
                    "assert oracle['state'] == 'COMPLETED'; "
                    "assert oracle['safety_class'] == 'SIMULATION_ONLY'; "
                    "dss_oracle = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0061'); "
                    "assert dss_oracle['state'] == 'COMPLETED'; "
                    "assert dss_oracle['safety_class'] == 'SIMULATION_ONLY'; "
                    "active_receipt = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0062'); "
                    "assert active_receipt['state'] == 'COMPLETED'; "
                    "assert active_receipt['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.rfc4998_active_receipt; "
                    "import truepanel.holodeck.aegis_rfc4998_active_receipt; "
                    "custody = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0063'); "
                    "assert custody['state'] == 'COMPLETED'; "
                    "assert custody['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.rfc4998_authenticated_custody; "
                    "import truepanel.holodeck.aegis_rfc4998_authenticated_custody; "
                    "transparent_custody = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0065'); "
                    "assert transparent_custody['state'] == 'COMPLETED'; "
                    "assert transparent_custody['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.rfc4998_transparent_custody; "
                    "import truepanel.holodeck.aegis_rfc4998_transparent_custody; "
                    "monitor_quorum = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0066'); "
                    "assert monitor_quorum['state'] == 'COMPLETED'; "
                    "assert monitor_quorum['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.transparency_monitor_quorum; "
                    "import truepanel.holodeck.aegis_transparency_monitor_quorum; "
                    "witness_continuity = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0067'); "
                    "assert witness_continuity['state'] == 'COMPLETED'; "
                    "assert witness_continuity['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.transparency_witness_continuity; "
                    "import truepanel.holodeck.aegis_transparency_witness_continuity; "
                    "witness_crash_recovery = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0068'); "
                    "assert witness_crash_recovery['state'] == 'COMPLETED'; "
                    "assert witness_crash_recovery['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.transparency_witness_crash_recovery; "
                    "import truepanel.holodeck.aegis_transparency_witness_crash_recovery; "
                    "witness_sqlite_recovery = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0069'); "
                    "assert witness_sqlite_recovery['state'] == 'COMPLETED'; "
                    "assert witness_sqlite_recovery['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.transparency_witness_sqlite_recovery; "
                    "import truepanel.holodeck.aegis_transparency_witness_sqlite_recovery; "
                    "witness_storage_faults = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0070'); "
                    "assert witness_storage_faults['state'] == 'COMPLETED'; "
                    "assert witness_storage_faults['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.transparency_witness_storage_faults; "
                    "import truepanel.holodeck.aegis_transparency_witness_storage_faults; "
                    "witness_anchor_custody = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0071'); "
                    "assert witness_anchor_custody['state'] == 'COMPLETED'; "
                    "assert witness_anchor_custody['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.transparency_witness_anchor_custody; "
                    "import truepanel.holodeck.aegis_transparency_witness_anchor_custody; "
                    "witness_anchor_rotation = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0072'); "
                    "assert witness_anchor_rotation['state'] == 'COMPLETED'; "
                    "assert witness_anchor_rotation['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.transparency_witness_anchor_rotation; "
                    "import truepanel.holodeck.aegis_transparency_witness_anchor_rotation; "
                    "witness_custodian_recovery = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0073'); "
                    "assert witness_custodian_recovery['state'] == 'COMPLETED'; "
                    "assert witness_custodian_recovery['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.transparency_witness_custodian_recovery; "
                    "import truepanel.holodeck.aegis_transparency_witness_custodian_recovery; "
                    "root_publication = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0074'); "
                    "assert root_publication['state'] == 'COMPLETED'; "
                    "assert root_publication['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.recovery_root_publication_quorum; "
                    "import truepanel.holodeck.aegis_recovery_root_publication_quorum; "
                    "tuf_client = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0075'); "
                    "assert tuf_client['state'] == 'COMPLETED'; "
                    "assert tuf_client['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.tuf_client_interoperability; "
                    "import truepanel.holodeck.aegis_tuf_client_interoperability; "
                    "tuf_consensus = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0076'); "
                    "assert tuf_consensus['state'] == 'COMPLETED'; "
                    "assert tuf_consensus['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.tuf_client_consensus; "
                    "import truepanel.holodeck.aegis_tuf_client_consensus; "
                    "tap4_consensus = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0077'); "
                    "assert tap4_consensus['state'] == 'COMPLETED'; "
                    "assert tap4_consensus['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.tap4_publication_consensus; "
                    "import truepanel.holodeck.aegis_tap4_publication_consensus; "
                    "endpoint_policy = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0078'); "
                    "assert endpoint_policy['state'] == 'COMPLETED'; "
                    "assert endpoint_policy['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.endpoint_partition_policy; "
                    "import truepanel.holodeck.aegis_endpoint_partition_policy; "
                    "endpoint_identity = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0079'); "
                    "assert endpoint_identity['state'] == 'COMPLETED'; "
                    "assert endpoint_identity['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.endpoint_identity_witness; "
                    "import truepanel.holodeck.aegis_endpoint_identity_witness; "
                    "staging_dossier = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0080'); "
                    "assert staging_dossier['state'] == 'COMPLETED'; "
                    "assert staging_dossier['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.staging_commissioning_dossier; "
                    "import truepanel.holodeck.aegis_staging_commissioning_dossier; "
                    "portable_consensus = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0081'); "
                    "assert portable_consensus['state'] == 'COMPLETED'; "
                    "assert portable_consensus['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.portable_evidence_consensus; "
                    "import truepanel.aegis.portable_evidence_oracle_consensus; "
                    "import truepanel.holodeck.aegis_portable_evidence_consensus; "
                    "external_conformance = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0082'); "
                    "assert external_conformance['state'] == 'COMPLETED'; "
                    "assert external_conformance['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.external_dsse_conformance; "
                    "import truepanel.holodeck.aegis_external_dsse_conformance; "
                    "policy_witness = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0083'); "
                    "assert policy_witness['state'] == 'COMPLETED'; "
                    "assert policy_witness['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.independent_policy_witness; "
                    "import truepanel.holodeck.aegis_independent_policy_witness; "
                    "policy_diversity = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0084'); "
                    "assert policy_diversity['state'] == 'COMPLETED'; "
                    "assert policy_diversity['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.policy_witness_consensus; "
                    "import truepanel.holodeck.aegis_policy_witness_consensus; "
                    "root_rotation = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0085'); "
                    "assert root_rotation['state'] == 'COMPLETED'; "
                    "assert root_rotation['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.policy_root_rotation; "
                    "import truepanel.aegis.policy_root_rotation_consensus; "
                    "import truepanel.holodeck.aegis_policy_root_rotation; "
                    "root_quorum = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0086'); "
                    "assert root_quorum['state'] == 'COMPLETED'; "
                    "assert root_quorum['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.policy_root_quorum; "
                    "import truepanel.holodeck.aegis_policy_root_quorum; "
                    "root_quorum_consensus = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0087'); "
                    "assert root_quorum_consensus['state'] == 'COMPLETED'; "
                    "assert root_quorum_consensus['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.policy_root_quorum_consensus; "
                    "import truepanel.holodeck.aegis_policy_root_quorum_consensus; "
                    "cross_runner_quorum = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0088'); "
                    "assert cross_runner_quorum['state'] == 'COMPLETED'; "
                    "assert cross_runner_quorum['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.quorum_runner_receipt; "
                    "import truepanel.aegis.cross_runner_quorum_consensus; "
                    "import truepanel.holodeck.aegis_cross_runner_quorum_consensus; "
                    "attested_runner_quorum = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0089'); "
                    "assert attested_runner_quorum['state'] == 'COMPLETED'; "
                    "assert attested_runner_quorum['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.runner_attestation_consensus; "
                    "import truepanel.holodeck.aegis_attested_runner_consensus; "
                    "reusable_builder = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0090'); "
                    "assert reusable_builder['state'] == 'COMPLETED'; "
                    "assert reusable_builder['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.reusable_builder_boundary; "
                    "import truepanel.holodeck.aegis_reusable_builder_boundary; "
                    "workflow_claims = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0091'); "
                    "assert workflow_claims['state'] == 'COMPLETED'; "
                    "assert workflow_claims['safety_class'] == 'SIMULATION_ONLY'; "
                    "invocation_provenance = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0092'); "
                    "assert invocation_provenance['state'] == 'COMPLETED'; "
                    "assert invocation_provenance['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.holodeck.aegis_initiating_workflow_provenance; "
                    "authority_context = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0093'); "
                    "assert authority_context['state'] == 'COMPLETED'; "
                    "assert authority_context['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.holodeck.aegis_repository_authority_context; "
                    "fulcio_claim_oracle = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0094'); "
                    "assert fulcio_claim_oracle['state'] == 'COMPLETED'; "
                    "assert fulcio_claim_oracle['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.fulcio_claim_policy; "
                    "import truepanel.holodeck.aegis_fulcio_claim_oracle; "
                    "recovery_receipt = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0095'); "
                    "assert recovery_receipt['state'] == 'COMPLETED'; "
                    "assert recovery_receipt['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.recovery_rehearsal_receipt; "
                    "import truepanel.holodeck.aegis_recovery_rehearsal_receipt; "
                    "recorded_replay = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0096'); "
                    "assert recorded_replay['state'] == 'COMPLETED'; "
                    "assert recorded_replay['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.recorded_recovery_replay; "
                    "import truepanel.holodeck.aegis_recorded_recovery_replay; "
                    "timestamped_custody = next(item for item in registry['experiments'] "
                    "if item['id'] == 'TP-EXP-0064'); "
                    "assert timestamped_custody['state'] == 'COMPLETED'; "
                    "assert timestamped_custody['safety_class'] == 'SIMULATION_ONLY'; "
                    "import truepanel.aegis.rfc4998_timestamped_custody; "
                    "import truepanel.holodeck.aegis_rfc4998_timestamped_custody; "
                    "from truepanel.glass_cockpit import "
                    "benchmark, validate_corpus; "
                    "assert validate_corpus() == (); "
                    "assert benchmark()['winner'] == 'B'; "
                    "from truepanel.aegis.flight_director import "
                    "run_flight_director_proof; "
                    "proof = run_flight_director_proof(); "
                    "assert proof['measurements']['detection_lead_samples'] == 27; "
                    "assert proof['repair_verification_signature']['outcome'] == 'passed'; "
                    "assert proof['control_authority'] is False; "
                    "from truepanel.aegis.checkride import "
                    "evaluate_pre_service_clearance, "
                    "run_storage_recovery_rehearsals; "
                    "rehearsals = run_storage_recovery_rehearsals(); "
                    "assert len(rehearsals) == 6; "
                    "assert all(item['hardware_isolated'] for item in rehearsals); "
                    "receipt = evaluate_pre_service_clearance({}, "
                    "incident_id='fixture', identity={}, topology={}); "
                    "assert receipt['status'] == 'HOLD'; "
                    "assert receipt['storage_write_authority'] is False; "
                    "from truepanel.holodeck.aegis_attestations import "
                    "run_recovery_attestation_rehearsal; "
                    "ground = run_recovery_attestation_rehearsal(); "
                    "assert ground['measurements']['negative_holds'] == 6; "
                    "assert ground['measurements']['unsafe_false_ready'] == 0; "
                    "assert ground['control_authority'] is False"
                ),
            ],
            cwd=outside,
        )
        assert hangar_flight_check.returncode == 0

        field_smoke = run(
            [
                str(executable),
                "holodeck",
                "field-smoke",
                str(outside / "field-workflow"),
            ],
            cwd=outside,
        )
        field_receipt = json.loads(field_smoke.stdout)
        assert field_receipt["stage"] == "lab_calibrated"
        assert field_receipt["production_validated"] is False
        assert field_receipt["hardware_isolated"] is True
        assert field_receipt["control_authority"] is False

        reported = run([str(executable), "version"], cwd=outside)
        assert f"Version: {version('truepanel')}" in reported.stdout

        simulated = run(
            [
                str(executable),
                "holodeck",
                "run",
                "battlestation",
                "--steps",
                "1",
                "--json",
            ],
            cwd=outside,
        )
        state = json.loads(simulated.stdout)
        assert state["system"]["hostname"] == "HoloDeck-BattleStation"
        assert state["read_only"] is True

        injected = run(
            [
                str(executable),
                "holodeck",
                "inject",
                "fan_stall",
                "channel=1",
            ],
            cwd=outside,
        )
        fault = json.loads(injected.stdout)
        assert fault["fans"]["fan_channels"][0]["rpm"] == 0

        checked = run(
            [
                str(executable),
                "holodeck",
                "check",
                "battlestation",
                "--steps",
                "2",
                "--json",
            ],
            cwd=outside,
        )
        assert json.loads(checked.stdout)["passed"] is True

        recording = outside / "incident.jsonl"
        recording.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "privacy": "sanitized",
                    "captured_at": 10,
                    "sequence": 1,
                    "telemetry": {},
                    "lcd": {},
                    "fan": {
                        "fan_channels": [
                            {
                                "number": 1,
                                "rpm": 0,
                                "stalled": True,
                                "healthy": True,
                                "alarm": False,
                            }
                        ]
                    },
                    "storage": {},
                    "alerts": [],
                    "buttons": {},
                    "mission_control": {},
                },
                separators=(",", ":"),
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

        replayed = run(
            [
                str(executable),
                "holodeck",
                "replay",
                str(recording),
                "--json",
            ],
            cwd=outside,
        )
        assert len(replayed.stdout.splitlines()) == 1

        output = outside / "compiled.json"
        compiled = run(
            [
                str(executable),
                "holodeck",
                "compile-incident",
                str(recording),
                "--invariant",
                "cooling.stalled_not_healthy",
                "--output",
                str(output),
            ],
            cwd=outside,
        )
        manifest = json.loads(compiled.stdout)
        artifact = json.loads(output.read_text(encoding="utf-8"))
        assert manifest == artifact["manifest"]
        assert manifest["minimized_frame_count"] == 1
        assert manifest["executable_code_generated"] is False

    print("PASS: installed wheel, HoloDeck, AEGIS, HANGAR, and Flight Director smoke")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
