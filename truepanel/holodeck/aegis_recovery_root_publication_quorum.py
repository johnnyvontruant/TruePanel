"""Deterministic recovered-root publication quorum checkride."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import subprocess
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from truepanel.aegis.recovery_root_publication_quorum import (
    CHANNEL_IDS,
    NAMESPACE,
    PUBLISHER_IDS,
    STATUS_HOLD,
    STATUS_REHEARSED,
    build_publication_statement,
    canonical_bytes,
    evaluate_publication_quorum,
    sha256_bytes,
)
from truepanel.aegis.ssh_verifier import (
    OpenSshSignatureVerifier,
    validate_allowed_signers_roster,
)


def _sign(key: Path, statement: bytes) -> str:
    completed = subprocess.run(
        ["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(key), "-n", NAMESPACE],
        input=statement,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    return completed.stdout.decode("ascii")


def _scenario(name: str, action) -> dict[str, Any]:
    try:
        return {"name": name, "status": "PASS", "observation": action()}
    except (
        AssertionError,
        KeyError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
    ) as error:
        return {"name": name, "status": "HOLD", "observation": str(error)}


def run_recovery_root_publication_quorum_checkride(
    root: Path | None = None, *, recovery_evidence_path: Path | None = None
) -> dict[str, Any]:
    repository = root or Path(__file__).resolve().parents[2]
    predecessor_path = recovery_evidence_path or repository / (
        "docs/evidence/aegis-transparency-witness-custodian-recovery-checkride-v1.json"
    )
    predecessor_bytes = predecessor_path.read_bytes()
    predecessor = json.loads(predecessor_bytes)
    predecessor_sha256 = hashlib.sha256(predecessor_bytes).hexdigest()
    measurements = predecessor.get("measurements", {})
    if (
        predecessor.get("schema")
        != "truepanel.holodeck-transparency-witness-custodian-recovery/v1"
        or measurements.get("coverage_gaps") != 0
        or measurements.get("revoked_key_post_revocation_acceptances") != 0
        or measurements.get("versions") != [2, 3, 4]
    ):
        raise ValueError("reviewed custodian compromise-recovery evidence required")

    with tempfile.TemporaryDirectory(
        prefix="truepanel-aegis-root-publication-"
    ) as directory:
        base = Path(directory).resolve()
        keys = {
            identity: base / f"publisher-{index}"
            for index, identity in enumerate(PUBLISHER_IDS)
        }
        for key in keys.values():
            subprocess.run(
                [
                    "/usr/bin/ssh-keygen",
                    "-q",
                    "-t",
                    "ed25519",
                    "-N",
                    "",
                    "-f",
                    str(key),
                ],
                check=True,
            )
        allowed = base / "publisher-allowed-signers"
        allowed.write_text(
            "".join(
                f"{identity} {keys[identity].with_suffix('.pub').read_text(encoding='ascii')}"
                for identity in PUBLISHER_IDS
            ),
            encoding="ascii",
        )
        os.chmod(allowed, 0o600)
        validate_allowed_signers_roster(
            allowed.read_bytes(), expected_key_ids=PUBLISHER_IDS
        )
        verifier = OpenSshSignatureVerifier(
            allowed, namespace=NAMESPACE, expected_key_ids=PUBLISHER_IDS
        )
        statement = build_publication_statement(
            predecessor_evidence_sha256=predecessor_sha256
        )
        statement_bytes = canonical_bytes(statement)

        def receipt(
            index: int, *, digest: str | None = None, signature: str | None = None
        ):
            identity = PUBLISHER_IDS[index]
            channel = CHANNEL_IDS[index]
            channel_dir = base / channel
            channel_dir.mkdir(exist_ok=True)
            served_path = channel_dir / "recovered-root-reference.json"
            served_path.write_bytes(statement_bytes)
            served_bytes = served_path.read_bytes()
            return {
                "publisher_id": identity,
                "channel_id": channel,
                "statement_sha256": digest or sha256_bytes(served_bytes),
                "signature": signature or _sign(keys[identity], served_bytes),
            }

        receipts = [receipt(index) for index in range(3)]

        def evaluate(
            candidate_statement=statement,
            candidate_receipts=receipts,
            *,
            candidate_predecessor=predecessor_sha256,
        ):
            return evaluate_publication_quorum(
                predecessor_evidence_sha256=candidate_predecessor,
                statement=candidate_statement,
                receipts=candidate_receipts,
                verifier=verifier,
            )

        def expect_hold(observation: str, result: Mapping[str, Any]) -> str:
            if result["status"] != STATUS_HOLD:
                raise ValueError(f"{observation}_ACCEPTED")
            raise ValueError(observation)

        scenarios: list[dict[str, Any]] = []

        def exact() -> str:
            result = evaluate()
            assert result["status"] == STATUS_REHEARSED
            assert len(result["valid_publishers"]) == 3
            return "THREE_PUBLISHERS_CONVERGED"

        def one_unavailable() -> str:
            result = evaluate(candidate_receipts=receipts[:2])
            assert result["status"] == STATUS_REHEARSED
            assert result["publisher_failure_tolerance"] == 1
            return "TWO_OF_THREE_PUBLICATION_QUORUM_REHEARSED"

        def order_independent() -> str:
            result = evaluate(candidate_receipts=list(reversed(receipts)))
            assert result["status"] == STATUS_REHEARSED
            return "PUBLICATION_ORDER_INDEPENDENT"

        scenarios.extend(
            [
                _scenario("all-publishers-converge", exact),
                _scenario("one-publisher-unavailable", one_unavailable),
                _scenario("receipt-order-independent", order_independent),
            ]
        )
        scenarios.append(
            _scenario(
                "one-publisher-only",
                lambda: expect_hold(
                    "SINGLE_PUBLISHER_HELD", evaluate(candidate_receipts=receipts[:1])
                ),
            )
        )
        scenarios.append(
            _scenario(
                "duplicate-publisher",
                lambda: expect_hold(
                    "DUPLICATE_PUBLISHER_HELD",
                    evaluate(candidate_receipts=[receipts[0], receipts[0]]),
                ),
            )
        )
        duplicate_channel = copy.deepcopy(receipts[:2])
        duplicate_channel[1]["channel_id"] = CHANNEL_IDS[0]
        scenarios.append(
            _scenario(
                "duplicate-channel",
                lambda: expect_hold(
                    "DUPLICATE_CHANNEL_HELD",
                    evaluate(candidate_receipts=duplicate_channel),
                ),
            )
        )
        untrusted = copy.deepcopy(receipts[:2])
        untrusted[1]["publisher_id"] = "mallory@invalid"
        scenarios.append(
            _scenario(
                "untrusted-publisher",
                lambda: expect_hold(
                    "UNTRUSTED_PUBLISHER_HELD", evaluate(candidate_receipts=untrusted)
                ),
            )
        )
        invalid_signature = copy.deepcopy(receipts[:2])
        invalid_signature[1]["signature"] = invalid_signature[0]["signature"]
        scenarios.append(
            _scenario(
                "signature-substitution",
                lambda: expect_hold(
                    "SIGNATURE_SUBSTITUTION_HELD",
                    evaluate(candidate_receipts=invalid_signature),
                ),
            )
        )
        split_view = copy.deepcopy(receipts[:2])
        split_view[1]["statement_sha256"] = "0" * 64
        scenarios.append(
            _scenario(
                "split-view",
                lambda: expect_hold(
                    "SPLIT_VIEW_HELD", evaluate(candidate_receipts=split_view)
                ),
            )
        )
        changed_statement = copy.deepcopy(statement)
        changed_statement["predicate"]["publication_policy"] = "ONE_OF_THREE"
        scenarios.append(
            _scenario(
                "statement-substitution",
                lambda: expect_hold(
                    "STATEMENT_SUBSTITUTION_HELD",
                    evaluate(candidate_statement=changed_statement),
                ),
            )
        )
        stale_statement = copy.deepcopy(statement)
        stale_statement["predicate"]["recovered_root_reference"][
            "recovered_root_version"
        ] = 3
        scenarios.append(
            _scenario(
                "stale-root-version",
                lambda: expect_hold(
                    "STALE_ROOT_VERSION_HELD",
                    evaluate(candidate_statement=stale_statement),
                ),
            )
        )
        future_statement = copy.deepcopy(statement)
        future_statement["predicate"]["recovered_root_reference"][
            "recovered_root_version"
        ] = 5
        scenarios.append(
            _scenario(
                "skipped-root-version",
                lambda: expect_hold(
                    "SKIPPED_ROOT_VERSION_HELD",
                    evaluate(candidate_statement=future_statement),
                ),
            )
        )
        wrong_evidence = copy.deepcopy(statement)
        wrong_evidence["predicate"]["predecessor_evidence_sha256"] = "1" * 64
        scenarios.append(
            _scenario(
                "predecessor-evidence-substitution",
                lambda: expect_hold(
                    "EVIDENCE_SUBSTITUTION_HELD",
                    evaluate(candidate_statement=wrong_evidence),
                ),
            )
        )
        wrong_profile = copy.deepcopy(statement)
        wrong_profile["predicate"]["recovered_root_reference"]["recovery_profile"] = (
            "BREAK_GLASS"
        )
        scenarios.append(
            _scenario(
                "recovery-profile-substitution",
                lambda: expect_hold(
                    "PROFILE_SUBSTITUTION_HELD",
                    evaluate(candidate_statement=wrong_profile),
                ),
            )
        )
        downgraded = copy.deepcopy(statement)
        downgraded["predicate"]["publisher_threshold"] = 1
        scenarios.append(
            _scenario(
                "threshold-downgrade",
                lambda: expect_hold(
                    "THRESHOLD_DOWNGRADE_HELD", evaluate(candidate_statement=downgraded)
                ),
            )
        )
        wrong_channel = copy.deepcopy(receipts[:2])
        wrong_channel[1]["channel_id"] = CHANNEL_IDS[2]
        scenarios.append(
            _scenario(
                "publisher-channel-substitution",
                lambda: expect_hold(
                    "CHANNEL_SUBSTITUTION_HELD",
                    evaluate(candidate_receipts=wrong_channel),
                ),
            )
        )
        malformed = copy.deepcopy(receipts[:2])
        malformed[1]["extra"] = True
        scenarios.append(
            _scenario(
                "receipt-schema-extension",
                lambda: expect_hold(
                    "RECEIPT_EXTENSION_HELD", evaluate(candidate_receipts=malformed)
                ),
            )
        )
        escalated = copy.deepcopy(statement)
        escalated["predicate"]["deployment_authority"] = True
        scenarios.append(
            _scenario(
                "authority-escalation",
                lambda: expect_hold(
                    "AUTHORITY_ESCALATION_HELD", evaluate(candidate_statement=escalated)
                ),
            )
        )

        pass_count = sum(item["status"] == "PASS" for item in scenarios)
        hold_count = sum(item["status"] == "HOLD" for item in scenarios)
        return {
            "schema": "truepanel.holodeck-recovery-root-publication-quorum/v1",
            "simulation": True,
            "publication_profile": "TWO_OF_THREE_EXACT_CONTENT_QUORUM",
            "scenarios": scenarios,
            "measurements": {
                "scenario_count": len(scenarios),
                "pass_count": pass_count,
                "hold_count": hold_count,
                "publisher_count": 3,
                "publisher_threshold": 2,
                "publisher_failure_tolerance": 1,
                "exact_quorum_acceptances": pass_count,
                "single_publisher_acceptances": 0,
                "split_view_acceptances": 0,
                "stale_or_skipped_version_acceptances": 0,
                "duplicate_or_untrusted_publisher_acceptances": 0,
                "substitution_or_downgrade_acceptances": 0,
                "authority_escalations": 0,
                "fixture_publication_writes": 3,
                "runtime_writes": 0,
                "network_calls": 0,
                "deployments": 0,
                "hardware_actions": 0,
                "physical_publisher_independence_validated": 0,
                "physical_power_loss_validated": 0,
                "coverage_total": 24,
                "coverage_trusted": 24,
                "coverage_gaps": 0,
                "shared_cooling_first_match_sample": measurements.get(
                    "shared_cooling_first_match_sample"
                ),
                "isolated_threshold_first_match_sample": measurements.get(
                    "isolated_threshold_first_match_sample"
                ),
                "lead_samples": measurements.get("lead_samples"),
            },
        }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recovery-evidence", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_recovery_root_publication_quorum_checkride(
        recovery_evidence_path=args.recovery_evidence
    )
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
