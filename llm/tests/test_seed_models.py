import hashlib
import json

import pytest

from llm.scripts.seed_models import seed


def make_store(source):
    blobs = source / "blobs"
    blobs.mkdir(parents=True)
    descriptors = []
    for content in (b"config", b"weights"):
        digest = hashlib.sha256(content).hexdigest()
        (blobs / f"sha256-{digest}").write_bytes(content)
        descriptors.append({"digest": f"sha256:{digest}"})
    manifest = {"config": descriptors[0], "layers": [descriptors[1]]}
    path = source / "manifests/registry.ollama.ai/library/qwen3/1.7b"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_seed_copies_only_selected_model(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "destination"
    manifest = make_store(source)
    seed(source, destination, "qwen3:1.7b")
    assert (destination / manifest.relative_to(source)).read_bytes() == manifest.read_bytes()
    assert len(list((destination / "blobs").iterdir())) == 2


def test_seed_refuses_nonempty_destination(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "destination"
    make_store(source)
    destination.mkdir()
    marker = destination / "existing"
    marker.write_text("keep", encoding="utf-8")
    with pytest.raises(ValueError, match="not empty"):
        seed(source, destination, "qwen3:1.7b")
    assert marker.read_text(encoding="utf-8") == "keep"


def test_seed_rejects_corrupt_blob(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "destination"
    make_store(source)
    next((source / "blobs").iterdir()).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        seed(source, destination, "qwen3:1.7b")


@pytest.mark.parametrize("model", ["../qwen3:1.7b", "qwen3:../tag", "qwen3", "qwen3:"])
def test_seed_rejects_unsafe_model_names(tmp_path, model):
    with pytest.raises(ValueError, match="explicit tag"):
        seed(tmp_path / "source", tmp_path / "destination", model)
