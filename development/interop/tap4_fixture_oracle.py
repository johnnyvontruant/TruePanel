#!/usr/bin/env python3
"""Export independently rooted offline TUF repositories for a TAP 4 oracle."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import tuf
from tuf_client_oracle import (
    ORACLE_VERSION,
    TARGET_PATH,
    _repository,
    _run_client,
    export_repository,
)

PUBLISHERS = ("publisher-alpha", "publisher-bravo", "publisher-charlie")


def export_tap4_fixture(publication: bytes, destination: Path) -> dict[str, object]:
    """Create three independent roots plus one divergent minority fixture."""
    roots: list[str] = []
    for publisher in PUBLISHERS:
        bootstrap, files = _repository(publication)
        downloaded, _requests = _run_client(bootstrap, files)
        if downloaded != publication:
            raise RuntimeError(f"ExactTargetBytesNotRecovered:{publisher}")
        export_repository(bootstrap, files, destination / publisher)
        roots.append(hashlib.sha256(bootstrap).hexdigest())

    split_root, split_files = _repository(b"minority split view")
    export_repository(
        split_root,
        split_files,
        destination / "publisher-charlie-split",
    )
    if len(set(roots)) != len(PUBLISHERS):
        raise RuntimeError("IndependentTrustRootsRequired")

    return {
        "schema": "truepanel.aegis-tap4-fixture-oracle-receipt/v1",
        "oracle": "python-tuf",
        "oracle_version": tuf.__version__,
        "publisher_ids": list(PUBLISHERS),
        "publisher_count": 3,
        "distinct_trust_roots": 3,
        "target_path": TARGET_PATH,
        "target_sha256": hashlib.sha256(publication).hexdigest(),
        "exact_target_bytes_verified": True,
        "divergent_minority_fixture": True,
        "network_calls": 0,
        "runtime_dependency": False,
        "production_trusted": False,
        "deployment_authority": False,
        "hardware_authority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("publication_evidence", type=Path)
    parser.add_argument("--export-repositories", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if tuf.__version__ != ORACLE_VERSION:
        raise RuntimeError(f"python-tuf {ORACLE_VERSION} required")
    receipt = export_tap4_fixture(
        args.publication_evidence.read_bytes(),
        args.export_repositories,
    )
    payload = json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
