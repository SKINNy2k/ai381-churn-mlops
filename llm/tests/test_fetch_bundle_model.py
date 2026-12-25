import hashlib
import io
import json

import pytest

from llm import bundle_entrypoint as bundle
from llm.scripts import fetch_bundle_model as fetch


def registry_fixture(monkeypatch):
    content = [b"config", b"weights", b"license"]
    digests = [hashlib.sha256(data).hexdigest() for data in content]
    manifest = json.dumps({
        "config": {"digest": f"sha256:{digests[0]}"},
        "layers": [
            {"digest": f"sha256:{digests[1]}", "mediaType": bundle.MODEL_MEDIA_TYPE},
            {"digest": f"sha256:{digests[2]}", "mediaType": "application/vnd.ollama.image.license"},
        ],
    }).encode()
    monkeypatch.setattr(bundle, "MANIFEST_SHA256", hashlib.sha256(manifest).hexdigest())
    responses = {f"{fetch.REGISTRY}/manifests/1.7b": manifest}
    responses.update({
        f"{fetch.REGISTRY}/blobs/sha256:{digest}": data
        for digest, data in zip(digests, content, strict=True)
    })
    calls = []

    def open_response(url, timeout):
        assert timeout == 120
        calls.append(url)
        return io.BytesIO(responses[url])

    monkeypatch.setattr(fetch.urllib.request, "urlopen", open_response)
    return responses, calls, digests


def test_fetch_creates_verified_store(monkeypatch, tmp_path):
    _, calls, digests = registry_fixture(monkeypatch)
    destination = tmp_path / "store"
    fetch.fetch_store(destination)
    bundle.verify_model(destination)
    assert len(calls) == 4
    assert (destination / "blobs" / f"sha256-{digests[1]}").read_bytes() == b"weights"


def test_fetch_rejects_changed_manifest_before_fetching_blobs(monkeypatch, tmp_path):
    responses, calls, _ = registry_fixture(monkeypatch)
    responses[f"{fetch.REGISTRY}/manifests/1.7b"] = b"{}"
    with pytest.raises(ValueError, match="pinned bundle"):
        fetch.fetch_store(tmp_path / "store")
    assert len(calls) == 1


def test_fetch_rejects_corrupt_blob(monkeypatch, tmp_path):
    responses, _, digests = registry_fixture(monkeypatch)
    responses[f"{fetch.REGISTRY}/blobs/sha256:{digests[1]}"] = b"corrupt"
    with pytest.raises(ValueError, match="checksum mismatch"):
        fetch.fetch_store(tmp_path / "store")


def test_fetch_refuses_nonempty_destination(monkeypatch, tmp_path):
    _, calls, _ = registry_fixture(monkeypatch)
    marker = tmp_path / "existing"
    marker.write_bytes(b"keep")
    with pytest.raises(ValueError, match="must be empty"):
        fetch.fetch_store(tmp_path)
    assert not calls
    assert marker.read_bytes() == b"keep"
