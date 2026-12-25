"""Mission Control composition service for Project AEGIS."""

from __future__ import annotations

import math
from copy import deepcopy
from statistics import fmean
from threading import Lock
from typing import Any

from truepanel.oracle import OracleEngine

from .assurance import evaluate_airworthiness
from .checkride import compose_storage_checkride
from .consequences import correlate_consequences
from .correlation import correlate_incident
from .coverage import coverage_matrix
from .flight_director import run_flight_director_proof
from .platform_witness import bind_platform_witness
from .policy import DEFAULT_CORRELATION_POLICY, CorrelationPolicy
from .rehearsal import rehearse_recovery_paths
from .requalification import renewal_guidance
from .temperature_authenticated_acceptance import (
    evaluate_authenticated_temperature_acceptance,
)
from .temperature_authenticated_label_join import (
    pending_temperature_authenticated_label_join,
)
from .temperature_authenticated_replay_review import (
    pending_temperature_authenticated_replay_review,
)
from .temperature_blinded_cohort_manifest import (
    pending_temperature_blinded_cohort_manifest,
)
from .temperature_calibration_admission import (
    pending_temperature_calibration_admission,
)
from .temperature_calibration_assessment import (
    pending_temperature_calibration_assessment,
)
from .temperature_calibration_candidate_appraisal import (
    pending_temperature_calibration_candidate_appraisal,
)
from .temperature_calibration_candidate_dossier import (
    pending_temperature_calibration_candidate_dossier,
)
from .temperature_calibration_corpus import (
    pending_temperature_calibration_corpus_import,
)
from .temperature_calibration_decision import pending_temperature_calibration_decision
from .temperature_confirmed_recording_intake import (
    pending_temperature_confirmed_recording_intake,
)
from .temperature_coverage import (
    build_temperature_coverage_candidate,
    rehearse_temperature_coverage,
)
from .temperature_coverage_appraisal import (
    appraise_temperature_coverage,
    temperature_coverage_implementation_sha256,
)
from .temperature_detector_result_binding import (
    pending_temperature_detector_result_binding,
)
from .temperature_field_checkride import pending_temperature_field_checkride
from .temperature_field_checkride_confirmation import (
    pending_temperature_field_checkride_confirmation,
)
from .temperature_field_checkride_plan import pending_temperature_field_checkride_plan
from .temperature_field_review_receipt import pending_temperature_field_review_receipt
from .temperature_governed_reviewer_roster import (
    pending_temperature_governed_reviewer_roster,
)
from .temperature_intake_bound_detector_result import (
    pending_temperature_intake_bound_detector_result,
)
from .temperature_label_blind_passive_replay import (
    pending_temperature_label_blind_passive_replay,
)
from .temperature_long_window_intake import pending_temperature_long_window_intake
from .temperature_ocsp_evidence_package import pending_ocsp_evidence_package
from .temperature_recording_intake import pending_temperature_recording_intake
from .temperature_reviewer_root_rotation import (
    pending_temperature_reviewer_root_rotation,
)
from .temperature_reviewer_signature_validity import (
    pending_temperature_reviewer_signature_validity,
)
from .temperature_reviewer_timestamp_witness import (
    pending_temperature_reviewer_timestamp_witness,
)
from .temperature_revocation_archive_renewal import (
    pending_revocation_archive_renewal,
)
from .temperature_revocation_evidence_package import (
    pending_revocation_evidence_package,
)
from .temperature_revocation_hash_tree_renewal import (
    pending_revocation_hash_tree_renewal,
)
from .temperature_rfc4998_interop_fixture import (
    pending_rfc4998_interoperability_fixture,
)
from .temperature_score_review import pending_temperature_score_review
from .temperature_statistical_calibration_contract import (
    pending_temperature_statistical_calibration_contract,
)
from .temperature_timestamp_trust_bundle import pending_timestamp_trust_bundle
from .temperature_timestamp_trust_rotation import pending_timestamp_trust_rotation
from .temperature_two_person_replay_review import (
    pending_temperature_two_person_replay_review,
)


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _average(values: list[float]) -> float | None:
    return fmean(values) if values else None


class AegisReliabilityEngine:
    """Add predictive outlook, incident correlation, and coverage evidence.

    Mission Control is a threaded HTTP service and several dashboard surfaces
    may read the same status endpoint. ORACLE therefore samples on a bounded
    telemetry cadence rather than once per browser request. Correlation still
    re-evaluates every request so a verified hard alert is presented
    immediately without training duplicate reads into the learned baseline.
    """

    def __init__(
        self,
        *,
        oracle: OracleEngine | None = None,
        correlation_policy: CorrelationPolicy | None = None,
        protection_evidence_provider: Any | None = None,
        platform_witness_provider: Any | None = None,
        sample_interval_seconds: float = 5.0,
    ) -> None:
        interval = _number(sample_interval_seconds)
        if interval is None or interval <= 0:
            raise ValueError("AEGIS sample interval must be finite and positive")

        self.oracle = oracle or OracleEngine()
        self.correlation_policy = correlation_policy or DEFAULT_CORRELATION_POLICY
        self.protection_evidence_provider = protection_evidence_provider
        self.platform_witness_provider = platform_witness_provider
        self.sample_interval_seconds = interval
        self.rehearsals = rehearse_recovery_paths()
        self.matrix = coverage_matrix(self.rehearsals)
        self.temperature_coverage_candidate = build_temperature_coverage_candidate(
            self.matrix,
            rehearse_temperature_coverage(),
        )
        # Import at construction time so package initialization remains acyclic.
        # This is a deterministic, hardware-isolated proof with no I/O authority.
        from truepanel.holodeck.aegis_temperature_blind_spot import (
            run_temperature_blind_spot_checkride,
        )
        from truepanel.holodeck.aegis_measured_recovery import measured_recovery_summary
        from truepanel.holodeck.aegis_cooling_evidence_gaps import cooling_evidence_gap_summary

        self.cooling_evidence_gap = deepcopy(cooling_evidence_gap_summary())
        self.measured_recovery = deepcopy(measured_recovery_summary())
        temperature_evidence = run_temperature_blind_spot_checkride()
        self.temperature_coverage_appraisal = appraise_temperature_coverage(
            self.matrix,
            self.temperature_coverage_candidate,
            temperature_evidence,
            implementation_sha256=temperature_coverage_implementation_sha256(
                run_temperature_blind_spot_checkride
            ),
        )
        self.temperature_development_acceptance = (
            evaluate_authenticated_temperature_acceptance(
                self.temperature_coverage_candidate,
                self.temperature_coverage_appraisal,
                None,
                None,
                None,
                now_utc="2026-10-10T04:30:00Z",
            )
        )
        self.temperature_field_checkride = pending_temperature_field_checkride(
            self.temperature_development_acceptance
        )
        self.temperature_recording_intake = pending_temperature_recording_intake(
            self.temperature_field_checkride
        )
        self.temperature_field_review_receipt = (
            pending_temperature_field_review_receipt(self.temperature_recording_intake)
        )
        self.temperature_calibration_admission = (
            pending_temperature_calibration_admission(
                self.temperature_field_review_receipt
            )
        )
        self.temperature_calibration_corpus_import = (
            pending_temperature_calibration_corpus_import(
                self.temperature_calibration_admission
            )
        )
        self.temperature_calibration_assessment = (
            pending_temperature_calibration_assessment(
                self.temperature_calibration_corpus_import
            )
        )
        self.temperature_long_window_intake = pending_temperature_long_window_intake(
            self.temperature_calibration_assessment
        )
        self.temperature_intake_bound_detector_result = (
            pending_temperature_intake_bound_detector_result(
                self.temperature_long_window_intake
            )
        )
        self.temperature_statistical_calibration_contract = (
            pending_temperature_statistical_calibration_contract()
        )
        self.temperature_blinded_cohort_manifest = (
            pending_temperature_blinded_cohort_manifest(
                self.temperature_statistical_calibration_contract
            )
        )
        self.temperature_authenticated_label_join = (
            pending_temperature_authenticated_label_join(
                self.temperature_blinded_cohort_manifest
            )
        )
        self.temperature_score_review = pending_temperature_score_review(
            self.temperature_authenticated_label_join
        )
        self.temperature_calibration_decision = (
            pending_temperature_calibration_decision(self.temperature_score_review)
        )
        self.temperature_calibration_candidate_dossier = (
            pending_temperature_calibration_candidate_dossier(
                self.temperature_calibration_decision
            )
        )
        self.temperature_calibration_candidate_appraisal = (
            pending_temperature_calibration_candidate_appraisal(
                self.temperature_calibration_candidate_dossier
            )
        )
        self.temperature_field_checkride_plan = (
            pending_temperature_field_checkride_plan(
                self.temperature_calibration_candidate_appraisal
            )
        )
        self.temperature_field_checkride_confirmation = (
            pending_temperature_field_checkride_confirmation(
                self.temperature_field_checkride_plan
            )
        )
        self.temperature_confirmed_recording_intake = (
            pending_temperature_confirmed_recording_intake(
                self.temperature_field_checkride_confirmation
            )
        )
        self.temperature_label_blind_passive_replay = (
            pending_temperature_label_blind_passive_replay(
                self.temperature_confirmed_recording_intake
            )
        )
        self.temperature_authenticated_replay_review = (
            pending_temperature_authenticated_replay_review(
                self.temperature_label_blind_passive_replay
            )
        )
        self.temperature_two_person_replay_review = (
            pending_temperature_two_person_replay_review(
                self.temperature_authenticated_replay_review
            )
        )
        self.temperature_governed_reviewer_roster = (
            pending_temperature_governed_reviewer_roster(
                self.temperature_two_person_replay_review
            )
        )
        self.temperature_reviewer_root_rotation = (
            pending_temperature_reviewer_root_rotation(
                self.temperature_governed_reviewer_roster
            )
        )
        self.temperature_reviewer_signature_validity = (
            pending_temperature_reviewer_signature_validity(
                self.temperature_reviewer_root_rotation
            )
        )
        self.temperature_reviewer_timestamp_witness = (
            pending_temperature_reviewer_timestamp_witness(
                self.temperature_reviewer_signature_validity
            )
        )
        self.temperature_timestamp_trust_bundle = pending_timestamp_trust_bundle(
            self.temperature_reviewer_timestamp_witness
        )
        self.temperature_timestamp_trust_rotation = pending_timestamp_trust_rotation(
            self.temperature_timestamp_trust_bundle
        )
        self.temperature_revocation_evidence_package = (
            pending_revocation_evidence_package(
                self.temperature_timestamp_trust_rotation
            )
        )
        self.temperature_ocsp_evidence_package = pending_ocsp_evidence_package(
            self.temperature_revocation_evidence_package
        )
        self.temperature_revocation_archive_renewal = (
            pending_revocation_archive_renewal(self.temperature_ocsp_evidence_package)
        )
        self.temperature_revocation_hash_tree_renewal = (
            pending_revocation_hash_tree_renewal(
                self.temperature_revocation_archive_renewal
            )
        )
        self.temperature_rfc4998_interoperability = (
            pending_rfc4998_interoperability_fixture(
                self.temperature_revocation_hash_tree_renewal
            )
        )
        self.temperature_detector_result_binding = (
            pending_temperature_detector_result_binding(
                self.temperature_calibration_assessment
            )
        )
        proof = run_flight_director_proof()
        self.flight_director = {
            "scenario": proof["scenario"],
            "simulation": True,
            "field_validated": False,
            "control_authority": False,
            # This proof is a packaged HoloDeck reference scenario, not a
            # diagnosis of whichever incident happens to be active live.
            # Presentation must fail closed until a future Flight Director
            # result explicitly binds itself to an incident ID.
            "presentation_scope": "reference_rehearsal",
            "evidence_maturity": "deterministic_lab_fixture",
            "incident_id": None,
            "applies_to_active_incident": False,
            "incident": proof["active_incident"],
            "timeline": proof["incident_time_machine"]["landmarks"],
            "topology": proof["causal_hardware_map"],
            "forecast": proof["safe_operating_envelope"],
            "rehearsals": proof["what_if_rehearsals"],
            "recovery_plan": proof["recovery_flight_plan"],
            "verification": proof["repair_verification_signature"],
            "measurements": proof["measurements"],
            "evidence_sha256": proof["evidence_sha256"],
        }
        self._sequence = 0
        self._last_sample_timestamp: float | None = None
        self._last_outlook: dict[str, Any] | None = None
        self._sample_lock = Lock()

    @staticmethod
    def _metrics(payload: dict[str, Any]) -> dict[str, float]:
        metrics: dict[str, float] = {}
        fans = _dict(payload.get("fans"))
        channels = [
            item for item in _list(fans.get("channels")) if isinstance(item, dict)
        ]
        monitored = [
            item for item in channels if item.get("monitored") is True
        ] or channels
        rpm = [
            value
            for item in monitored
            if (value := _number(item.get("rpm"))) is not None
        ]
        pwm = [
            value
            for item in monitored
            if (value := _number(item.get("pwm"))) is not None and value > 0
        ]
        if (value := _average(rpm)) is not None:
            metrics["fan.rpm"] = value
        if (value := _average(pwm)) is not None:
            metrics["fan.pwm"] = value

        storage = _dict(payload.get("storage"))
        drive_temperatures = []
        for item in _list(storage.get("temperatures")):
            if not isinstance(item, dict):
                continue
            value = _number(item.get("temperature_c", item.get("temp")))
            if value is not None:
                drive_temperatures.append(value)
        if drive_temperatures:
            metrics["drive.temperature_c"] = max(drive_temperatures)

        reallocated = []
        for item in _list(storage.get("smart")):
            if not isinstance(item, dict):
                continue
            value = _number(item.get("reallocated"))
            if value is not None:
                reallocated.append(value)
        if reallocated:
            metrics["drive.smart_reallocated"] = max(reallocated)

        control = _dict(fans.get("control"))
        hottest = _number(control.get("thermal_hottest_temperature_c"))
        if hottest is not None:
            metrics["cpu.temperature_c"] = hottest

        primary = next(
            (
                item
                for item in _list(payload.get("network"))
                if isinstance(item, dict) and item.get("primary") is True
            ),
            None,
        )
        if primary:
            speed = _number(primary.get("speed_mbps", primary.get("link_mbps")))
            errors = _number(primary.get("errors"))
            if speed is not None:
                metrics["network.link_mbps"] = speed
            if errors is not None:
                metrics["network.errors"] = errors
        return metrics

    @staticmethod
    def _hard_faults(cards: list[dict[str, Any]]) -> tuple[str, ...]:
        codes = {str(card.get("code") or "") for card in cards}
        hard = set()
        if "cooling.fan_stall" in codes:
            hard.add("fan.rpm")
        if "thermal.high_temperature" in codes:
            hard.update(("drive.temperature_c", "cpu.temperature_c"))
        if "network.link_down" in codes:
            hard.add("network.link_mbps")
        if codes & {"storage.smart_warning", "storage.disk_faulted"}:
            hard.add("drive.smart_reallocated")
        return tuple(hard)

    def _observe_oracle(
        self,
        *,
        source_timestamp: float | None,
        metrics: dict[str, float],
        hard_faults: tuple[str, ...],
    ) -> tuple[dict[str, Any], float, bool]:
        with self._sample_lock:
            self._sequence += 1
            timestamp = source_timestamp
            if timestamp is None:
                if self._last_sample_timestamp is None:
                    timestamp = float(self._sequence) * self.sample_interval_seconds
                else:
                    timestamp = (
                        self._last_sample_timestamp + self.sample_interval_seconds
                    )

            fresh = (
                self._last_outlook is None
                or self._last_sample_timestamp is None
                or timestamp - self._last_sample_timestamp
                >= self.sample_interval_seconds
            )
            if fresh:
                self._last_outlook = self.oracle.observe(
                    timestamp=timestamp,
                    metrics=metrics,
                    hard_faults=hard_faults,
                )
                self._last_sample_timestamp = timestamp

            return (
                deepcopy(self._last_outlook or {}),
                float(self._last_sample_timestamp or timestamp),
                fresh,
            )

    @staticmethod
    def _topology(payload: dict[str, Any]) -> dict[str, Any]:
        """Summarize physical-topology evidence available this sample.

        This never invents a bay: a drive that could not be resolved to a
        physical bay by :mod:`truepanel.hardware.drive_localization` is
        reported as ``hottest_drive_bay: None`` and
        ``hottest_drive_localized: False`` rather than guessed, matching the
        project's existing rule that uncertainty must be preserved, not
        hidden, when topology evidence is incomplete.
        """

        storage = _dict(payload.get("storage"))
        entries = [
            item
            for item in _list(storage.get("temperatures"))
            if isinstance(item, dict)
        ]

        hottest: dict[str, Any] | None = None
        hottest_value: float | None = None
        for item in entries:
            value = _number(item.get("temperature_c", item.get("temp")))
            if value is None:
                continue
            if hottest_value is None or value > hottest_value:
                hottest_value = value
                hottest = item

        bay = hottest.get("bay") if hottest else None
        known_bays = sum(1 for item in entries if item.get("bay") is not None)

        return {
            "hottest_drive_temperature_c": hottest_value,
            "hottest_drive_bay": bay,
            "hottest_drive_localized": bay is not None,
            "drives_with_known_bay": known_bays,
            "drives_observed": len(entries),
        }

    def observe(self, payload: dict[str, Any]) -> dict[str, Any]:
        source_timestamp = _number(payload.get("timestamp"))
        cards = [
            item
            for item in _list(payload.get("operator_guidance"))
            if isinstance(item, dict)
        ]
        metrics = self._metrics(payload)
        outlook, sampled_at, fresh = self._observe_oracle(
            source_timestamp=source_timestamp,
            metrics=metrics,
            hard_faults=self._hard_faults(cards),
        )
        incident = correlate_incident(cards, outlook, policy=self.correlation_policy)
        if incident:
            incident["consequence_context"] = correlate_consequences(
                incident,
                _dict(payload.get("sentinel")),
                _dict(payload.get("lifeline")),
            )
        working_payload = payload
        passive_evidence = None
        platform_witness: dict[str, Any] = {}
        if self.platform_witness_provider is not None:
            try:
                platform_witness = _dict(self.platform_witness_provider.observe())
            except (OSError, RuntimeError, TypeError, ValueError, AttributeError):
                platform_witness = {}
            if platform_witness:
                working_payload = bind_platform_witness(
                    working_payload,
                    platform_witness,
                )
        if incident and self.protection_evidence_provider is not None:
            try:
                passive_evidence = self.protection_evidence_provider.observe(
                    incident_id=str(incident.get("incident_id") or "")
                )
            except (OSError, RuntimeError, TypeError, ValueError, AttributeError):
                passive_evidence = {
                    "read_only": True,
                    "control_authority": False,
                    "restore_verified": False,
                    "hold_reason": "passive evidence provider unavailable",
                }
            backup_context = _dict(_dict(passive_evidence).get("backup_context"))
            recovery_platform_witness = _dict(
                _dict(passive_evidence).get("platform_witness")
            )
            if backup_context and working_payload is payload:
                working_payload = deepcopy(payload)
            if backup_context:
                working_payload["backup_context"] = backup_context
            if recovery_platform_witness and not platform_witness:
                working_payload = bind_platform_witness(
                    working_payload,
                    recovery_platform_witness,
                )
        active_flight_director = compose_storage_checkride(working_payload, incident)
        policy_description = self.correlation_policy.describe()
        airworthiness = evaluate_airworthiness(
            payload=working_payload,
            coverage_matrix=self.matrix,
            correlation_policy=policy_description,
        )
        airworthiness["renewal"] = renewal_guidance(airworthiness)
        return {
            "schema_version": 1,
            "project": "AEGIS",
            "read_only": True,
            "production_mutation": False,
            "state": "INCIDENT" if incident else outlook.get("state", "NORMAL"),
            "active_incident": incident,
            "oracle": outlook,
            "sampling": {
                "sampled_at": sampled_at,
                "source_timestamp": source_timestamp,
                "fresh_sample": fresh,
                "minimum_interval_seconds": self.sample_interval_seconds,
                "request_count": self._sequence,
            },
            "coverage_matrix": self.matrix,
            "measured_recovery": self.measured_recovery,
            "cooling_evidence_gap": self.cooling_evidence_gap,
            "coverage_candidate": self.temperature_coverage_candidate,
            "coverage_appraisal": self.temperature_coverage_appraisal,
            "coverage_development_acceptance": self.temperature_development_acceptance,
            "coverage_field_checkride": self.temperature_field_checkride,
            "coverage_recording_intake": self.temperature_recording_intake,
            "coverage_field_review_receipt": self.temperature_field_review_receipt,
            "coverage_calibration_admission": self.temperature_calibration_admission,
            "coverage_calibration_corpus_import": self.temperature_calibration_corpus_import,
            "coverage_calibration_assessment": self.temperature_calibration_assessment,
            "coverage_long_window_intake": self.temperature_long_window_intake,
            "coverage_intake_bound_detector_result": self.temperature_intake_bound_detector_result,
            "coverage_statistical_calibration_contract": self.temperature_statistical_calibration_contract,
            "coverage_blinded_cohort_manifest": self.temperature_blinded_cohort_manifest,
            "coverage_authenticated_label_join": self.temperature_authenticated_label_join,
            "coverage_score_review": self.temperature_score_review,
            "coverage_calibration_decision": self.temperature_calibration_decision,
            "coverage_calibration_candidate_dossier": self.temperature_calibration_candidate_dossier,
            "coverage_calibration_candidate_appraisal": self.temperature_calibration_candidate_appraisal,
            "coverage_field_checkride_plan": self.temperature_field_checkride_plan,
            "coverage_field_checkride_confirmation": self.temperature_field_checkride_confirmation,
            "coverage_confirmed_recording_intake": self.temperature_confirmed_recording_intake,
            "coverage_label_blind_passive_replay": self.temperature_label_blind_passive_replay,
            "coverage_authenticated_replay_review": self.temperature_authenticated_replay_review,
            "coverage_two_person_replay_review": self.temperature_two_person_replay_review,
            "coverage_governed_reviewer_roster": self.temperature_governed_reviewer_roster,
            "coverage_reviewer_root_rotation": self.temperature_reviewer_root_rotation,
            "coverage_reviewer_signature_validity": self.temperature_reviewer_signature_validity,
            "coverage_reviewer_timestamp_witness": self.temperature_reviewer_timestamp_witness,
            "coverage_timestamp_trust_bundle": self.temperature_timestamp_trust_bundle,
            "coverage_timestamp_trust_rotation": self.temperature_timestamp_trust_rotation,
            "coverage_revocation_evidence_package": self.temperature_revocation_evidence_package,
            "coverage_ocsp_evidence_package": self.temperature_ocsp_evidence_package,
            "coverage_revocation_archive_renewal": self.temperature_revocation_archive_renewal,
            "coverage_revocation_hash_tree_renewal": self.temperature_revocation_hash_tree_renewal,
            "coverage_rfc4998_interoperability": self.temperature_rfc4998_interoperability,
            "coverage_detector_result_binding": self.temperature_detector_result_binding,
            "correlation_policy": policy_description,
            "coverage_summary": {
                "total": self.matrix["total"],
                "trusted": self.matrix["trusted"],
                "gaps": self.matrix["gaps"],
            },
            "topology": self._topology(payload),
            "passive_evidence": passive_evidence,
            "airworthiness": airworthiness,
            "flight_director": active_flight_director or self.flight_director,
        }


__all__ = ["AegisReliabilityEngine"]
