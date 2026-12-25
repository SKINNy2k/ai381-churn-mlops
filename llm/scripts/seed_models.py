"""Copy one existing Ollama library model into an empty, separate volume."""

import hashlib
import json
import os
import re
from pathlib import Path

MODEL_PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
DIGEST = re.compile(r"sha256:([a-f0-9]{64})")


def seed(source: Path, destination: Path, model: str) -> None:
    name, separator, tag = model.rpartition(":")
    if not separator or not MODEL_PART.fullmatch(name) or not MODEL_PART.fullmatch(tag):
        raise ValueError("Use a library model name with an explicit tag, such as qwen3:1.7b")

    relative_manifest = Path("manifests/registry.ollama.ai/library") / name / tag
    manifest_bytes = (source / relative_manifest).read_bytes()
    manifest = json.loads(manifest_bytes)
    layers = manifest.get("layers")
    if not isinstance(layers, list) or not layers or not isinstance(manifest.get("config"), dict):
        raise ValueError("Invalid Ollama manifest")

    digests = []
    for item in [manifest["config"], *layers]:
        match = DIGEST.fullmatch(item.get("digest", ""))
        if not match:
            raise ValueError("Invalid blob digest")
        digests.append(match.group(1))

    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError("Destination model store is not empty; refusing to overwrite it")

    blobs = destination / "blobs"
    blobs.mkdir()
    for digest in dict.fromkeys(digests):
        blob_name = f"sha256-{digest}"
        checksum = hashlib.sha256()
        with (source / "blobs" / blob_name).open("rb") as src, (blobs / blob_name).open("xb") as dst:
            while chunk := src.read(1024 * 1024):
                checksum.update(chunk)
                dst.write(chunk)
        if checksum.hexdigest() != digest:
            raise ValueError(f"Checksum mismatch for {blob_name}")

    target_manifest = destination / relative_manifest
    target_manifest.parent.mkdir(parents=True, exist_ok=True)
    with target_manifest.open("xb") as dst:
        dst.write(manifest_bytes)


if __name__ == "__main__":
    try:
        seed(Path("/source"), Path("/data/models"), os.environ["OLLAMA_MODEL"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise SystemExit(f"Model seed failed: {exc}") from exc
    print("Selected model copied and verified.")
