"""Fetch the pinned bundle's model store on a CI runner and verify every blob."""

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

from llm import bundle_entrypoint as bundle

REGISTRY = "https://registry.ollama.ai/v2/library/qwen3"
MAX_MANIFEST_BYTES = 1024 * 1024


def fetch_store(destination: Path) -> None:
    """Populate a new store, rejecting any change to the registry's tagged manifest."""
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError("Destination model store must be empty")

    manifest_url = f"{REGISTRY}/manifests/1.7b"
    with urllib.request.urlopen(manifest_url, timeout=120) as response:
        raw = response.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES or hashlib.sha256(raw).hexdigest() != bundle.MANIFEST_SHA256:
        raise ValueError("Registry manifest does not match the pinned bundle")
    manifest = json.loads(raw)
    blobs = destination / "blobs"
    blobs.mkdir()
    for item in [manifest["config"], *manifest["layers"]]:
        match = bundle.DIGEST.fullmatch(item.get("digest", ""))
        if not match:
            raise ValueError("Invalid model blob digest")
        digest = match.group(1)
        path = blobs / f"sha256-{digest}"
        if path.exists():
            continue
        checksum = hashlib.sha256()
        with urllib.request.urlopen(f"{REGISTRY}/blobs/sha256:{digest}", timeout=120) as response:
            with path.open("xb") as output:
                while chunk := response.read(1024 * 1024):
                    checksum.update(chunk)
                    output.write(chunk)
        if checksum.hexdigest() != digest:
            raise ValueError("Registry blob checksum mismatch")

    manifest_path = destination / bundle.MANIFEST
    manifest_path.parent.mkdir(parents=True)
    with manifest_path.open("xb") as output:
        output.write(raw)
    bundle.verify_model(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    fetch_store(args.destination)
    print("Pinned bundle model store verified.")


if __name__ == "__main__":
    main()
