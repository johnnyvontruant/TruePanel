#!/usr/bin/env python3
"""Run an offline python-tuf client against exact AEGIS publication evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import tuf
from securesystemslib.signer import CryptoSigner
from tuf.api.exceptions import DownloadHTTPError
from tuf.api.metadata import (
    Metadata,
    MetaFile,
    Root,
    Snapshot,
    TargetFile,
    Targets,
    Timestamp,
)
from tuf.ngclient import Updater
from tuf.ngclient.fetcher import FetcherInterface

ORACLE_VERSION = "7.0.1"
TARGET_PATH = "aegis/recovered-root-publication-evidence.json"
BASE = "https://holodeck.invalid/"


class MemoryFetcher(FetcherInterface):
    """Serve a fixed repository map without network access."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files
        self.requests: list[str] = []

    def _fetch(self, url: str) -> Iterator[bytes]:
        self.requests.append(url)
        try:
            yield self.files[url]
        except KeyError as error:
            raise DownloadHTTPError(f"No fixture at {url}", 404) from error


def _repository(target: bytes) -> tuple[bytes, dict[str, bytes]]:
    expires = datetime(2037, 1, 1, tzinfo=UTC)
    roles = {
        "root": Metadata(Root(expires=expires, consistent_snapshot=False)),
        "targets": Metadata(Targets(expires=expires)),
        "snapshot": Metadata(Snapshot(expires=expires)),
        "timestamp": Metadata(Timestamp(expires=expires)),
    }
    signers = {name: CryptoSigner.generate_ecdsa() for name in roles}
    root = roles["root"].signed
    for name, signer in signers.items():
        root.add_key(signer.public_key, name)
    roles["targets"].signed.targets[TARGET_PATH] = TargetFile.from_data(
        TARGET_PATH, target, ["sha256"]
    )
    for name in ("targets", "snapshot", "timestamp", "root"):
        roles[name].sign(signers[name])
    metadata = {name: item.to_bytes() for name, item in roles.items()}
    # Bind dependent metadata to the exact serialized bytes actually served.
    roles["snapshot"].signed.meta["targets.json"] = MetaFile.from_data(
        1, metadata["targets"], ["sha256"]
    )
    roles["snapshot"].signatures.clear()
    roles["snapshot"].sign(signers["snapshot"])
    metadata["snapshot"] = roles["snapshot"].to_bytes()
    roles["timestamp"].signed.snapshot_meta = MetaFile.from_data(
        1, metadata["snapshot"], ["sha256"]
    )
    roles["timestamp"].signatures.clear()
    roles["timestamp"].sign(signers["timestamp"])
    metadata["timestamp"] = roles["timestamp"].to_bytes()
    files = {
        f"{BASE}metadata/timestamp.json": metadata["timestamp"],
        f"{BASE}metadata/snapshot.json": metadata["snapshot"],
        f"{BASE}metadata/targets.json": metadata["targets"],
        f"{BASE}targets/{TARGET_PATH}": target,
    }
    return metadata["root"], files


def export_repository(
    bootstrap: bytes, files: dict[str, bytes], destination: Path
) -> None:
    """Export the exact ephemeral repository for a second offline client."""
    (destination / "metadata").mkdir(parents=True, exist_ok=True)
    (destination / "targets" / Path(TARGET_PATH).parent).mkdir(parents=True, exist_ok=True)
    (destination / "metadata" / "root.json").write_bytes(bootstrap)
    for url, payload in files.items():
        relative = url.removeprefix(BASE)
        path = destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)


def _run_client(bootstrap: bytes, files: dict[str, bytes]) -> tuple[bytes, list[str]]:
    fetcher = MemoryFetcher(files)
    with tempfile.TemporaryDirectory(prefix="truepanel-tuf-client-") as directory:
        base = Path(directory)
        updater = Updater(
            str(base / "metadata"),
            f"{BASE}metadata/",
            str(base / "targets"),
            f"{BASE}targets/",
            fetcher,
            bootstrap=bootstrap,
        )
        updater.refresh()
        target = updater.get_targetinfo(TARGET_PATH)
        if target is None:
            raise RuntimeError("TargetNotFound")
        path = updater.download_target(target)
        return Path(path).read_bytes(), fetcher.requests


def build_receipt(
    publication_evidence: bytes,
    repository: tuple[bytes, dict[str, bytes]] | None = None,
) -> dict[str, object]:
    """Return only stable claims from an ephemeral standards-client rehearsal."""
    bootstrap, files = repository or _repository(publication_evidence)
    downloaded, requests = _run_client(bootstrap, files)
    if downloaded != publication_evidence:
        raise RuntimeError("ExactTargetBytesNotRecovered")

    held: list[str] = []
    mutations = {
        "target-substitution": (bootstrap, {**files, f"{BASE}targets/{TARGET_PATH}": b"substituted"}),
        "missing-target": (bootstrap, {key: value for key, value in files.items() if key != f"{BASE}targets/{TARGET_PATH}"}),
        "snapshot-substitution": (bootstrap, {**files, f"{BASE}metadata/snapshot.json": b"{}"}),
        "wrong-bootstrap": (_repository(b"unrelated trust root")[0], files),
    }
    for name, (candidate_root, candidate_files) in mutations.items():
        try:
            _run_client(candidate_root, candidate_files)
        except Exception:  # noqa: BLE001 - every oracle rejection is evidence here
            held.append(name)
        else:
            raise RuntimeError(f"UnsafeOracleAcceptance:{name}")

    digest = hashlib.sha256(publication_evidence).hexdigest()
    return {
        "schema": "truepanel.aegis-tuf-client-oracle-receipt/v1",
        "oracle": "python-tuf",
        "oracle_version": tuf.__version__,
        "target_path": TARGET_PATH,
        "target_sha256": digest,
        "bootstrap_verified": True,
        "refresh_verified": True,
        "exact_target_bytes_verified": True,
        "positive_scenarios": 1,
        "negative_scenarios": len(held),
        "held_faults": sorted(held),
        "unsafe_acceptances": 0,
        "network_calls": 0,
        "runtime_dependency": False,
        "production_trusted": False,
        "deployment_authority": False,
        "hardware_authority": False,
        "request_count": len(requests),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("publication_evidence", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--export-repository", type=Path)
    args = parser.parse_args()
    if tuf.__version__ != ORACLE_VERSION:
        raise RuntimeError(f"python-tuf {ORACLE_VERSION} required")
    publication_evidence = args.publication_evidence.read_bytes()
    repository = _repository(publication_evidence)
    receipt = build_receipt(publication_evidence, repository)
    if args.export_repository:
        export_repository(*repository, args.export_repository)
    payload = json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
