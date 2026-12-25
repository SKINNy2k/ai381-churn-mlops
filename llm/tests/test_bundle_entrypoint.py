"""Offline checks for the Linux bundle supervisor and model verification."""

import hashlib
import io
import json
import signal
import threading
import time
from pathlib import Path

import pytest

from llm import bundle_entrypoint as bundle


def make_store(root, monkeypatch):
    content = b"test config"
    digest = hashlib.sha256(content).hexdigest()
    blob = root / "blobs" / f"sha256-{digest}"
    blob.parent.mkdir(parents=True)
    blob.write_bytes(content)
    license_data = b"test license"
    license_digest = hashlib.sha256(license_data).hexdigest()
    (blob.parent / f"sha256-{license_digest}").write_bytes(license_data)
    weights = b"test model weights"
    weights_digest = hashlib.sha256(weights).hexdigest()
    (blob.parent / f"sha256-{weights_digest}").write_bytes(weights)
    manifest = json.dumps({
        "config": {"digest": f"sha256:{digest}"},
        "layers": [
            {"digest": f"sha256:{license_digest}", "mediaType": "application/vnd.ollama.image.license"},
            {"digest": f"sha256:{weights_digest}", "mediaType": bundle.MODEL_MEDIA_TYPE},
        ],
    }).encode()
    path = root / bundle.MANIFEST
    path.parent.mkdir(parents=True)
    path.write_bytes(manifest)
    monkeypatch.setattr(bundle, "MANIFEST_SHA256", hashlib.sha256(manifest).hexdigest())
    return blob


def test_verifies_model_and_copies_license(tmp_path, monkeypatch):
    root = tmp_path / "models"
    make_store(root, monkeypatch)
    output = tmp_path / "licenses" / "LICENSE"
    bundle.verify_model(root, output)
    assert output.read_bytes() == b"test license"
    with pytest.raises(FileExistsError):
        bundle.verify_model(root, output)


@pytest.mark.parametrize("damage", ["manifest", "blob", "extra", "missing"])
def test_rejects_invalid_model_store(tmp_path, monkeypatch, damage):
    root = tmp_path / "models"
    blob = make_store(root, monkeypatch)
    if damage == "manifest":
        (root / bundle.MANIFEST).write_bytes(b"{}")
    elif damage == "blob":
        blob.write_bytes(b"corrupt")
    elif damage == "extra":
        (root / "other-model").write_bytes(b"unexpected")
    else:
        blob.unlink()
    with pytest.raises(ValueError):
        bundle.verify_model(root)


def test_server_readiness_checks_selected_model(monkeypatch):
    class Process:
        def poll(self):
            return None

    def response(_url, timeout):
        assert timeout == 2
        return io.BytesIO(json.dumps({"models": [{"name": bundle.MODEL}]}).encode())

    monkeypatch.setattr(bundle.urllib.request, "urlopen", response)
    bundle.wait_for_server(Process(), threading.Event(), time.monotonic() + 5)


def test_server_and_loader_failures_are_detected():
    class Exited:
        def poll(self):
            return 1

    with pytest.raises(RuntimeError, match="Ollama exited"):
        bundle.wait_for_server(Exited(), threading.Event(), time.monotonic() + 5)
    with pytest.raises(RuntimeError, match="Ollama exited"):
        bundle.wait_for_load(Exited(), Exited(), threading.Event(), time.monotonic() + 5)

    class Running:
        def poll(self):
            return None

    with pytest.raises(RuntimeError, match="failed to load"):
        bundle.wait_for_load(Exited(), Running(), threading.Event(), time.monotonic() + 5)


def test_load_model_requests_preload_without_generation(monkeypatch):
    def response(request, timeout):
        data = json.loads(request.data)
        assert request.full_url == f"{bundle.OLLAMA_URL}/api/generate"
        assert data["model"] == bundle.MODEL and data["prompt"] == "" and data["stream"] is False
        return io.BytesIO(b'{"done":true}')

    monkeypatch.setattr(bundle.urllib.request, "urlopen", response)
    bundle.load_model()


def test_shutdown_signals_only_running_owned_groups(monkeypatch):
    signals = []

    class Process:
        def __init__(self, pid, code=None):
            self.pid, self.code = pid, code

        def poll(self):
            return self.code

        def wait(self, timeout):
            return 0

    monkeypatch.setattr(bundle.os, "killpg", lambda pid, sig: signals.append((pid, sig)), raising=False)
    bundle.stop_processes([Process(101), Process(102), Process(103, 0)])
    assert signals == [(102, signal.SIGTERM), (101, signal.SIGTERM)]


def test_timeout_bounds(monkeypatch):
    monkeypatch.setenv("BUNDLE_STARTUP_TIMEOUT_SECONDS", "1")
    with pytest.raises(ValueError):
        bundle.startup_timeout()
    monkeypatch.setenv("BUNDLE_STARTUP_TIMEOUT_SECONDS", "600")
    assert bundle.startup_timeout() == 600


def set_runtime_environment(monkeypatch):
    for key in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                "OLLAMA_MODELS", "OLLAMA_NOPRUNE", "OLLAMA_HOST", "OLLAMA_BASE_URL"):
        monkeypatch.setenv(key, "/root/.ollama")


@pytest.fixture
def model_links(monkeypatch):
    # Windows may deny symlink creation without Developer Mode. The bundle
    # runs on Linux, so simulate link operations on Windows for offline tests.
    if bundle.os.name != "nt":
        return
    links = {}
    original_is_symlink = Path.is_symlink
    original_readlink = Path.readlink

    def symlink_to(path, target, target_is_directory=False):
        if path in links:
            raise FileExistsError(str(path))
        links[path] = target

    def is_symlink(path):
        return path in links or original_is_symlink(path)

    def readlink(path):
        return links[path] if path in links else original_readlink(path)

    monkeypatch.setattr(Path, "symlink_to", symlink_to)
    monkeypatch.setattr(Path, "is_symlink", is_symlink)
    monkeypatch.setattr(Path, "readlink", readlink)


def test_runtime_uses_readable_bundle_and_writable_tmp(monkeypatch, tmp_path, model_links):
    root = tmp_path / "models"
    make_store(root, monkeypatch)
    runtime = tmp_path / "runtime"
    monkeypatch.setattr(bundle, "MODEL_ROOT", root)
    monkeypatch.setattr(bundle, "RUNTIME_ROOT", runtime)
    monkeypatch.setattr(bundle.os, "geteuid", lambda: 10001, raising=False)
    set_runtime_environment(monkeypatch)
    bundle.check_runtime()
    assert bundle.os.environ["OLLAMA_MODELS"] == str(runtime / "models")
    assert bundle.os.environ["OLLAMA_NOPRUNE"] == "1"
    for key in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"):
        path = Path(bundle.os.environ[key])
        assert path.is_relative_to(runtime) and path.is_dir()


def test_runtime_rejects_wrong_uid_and_unreadable_blob(monkeypatch, tmp_path):
    root = tmp_path / "models"
    blob = make_store(root, monkeypatch)
    monkeypatch.setattr(bundle, "MODEL_ROOT", root)
    monkeypatch.setattr(bundle, "RUNTIME_ROOT", tmp_path / "runtime")
    set_runtime_environment(monkeypatch)
    monkeypatch.setattr(bundle.os, "geteuid", lambda: 0, raising=False)
    with pytest.raises(PermissionError, match="UID 10001"):
        bundle.check_runtime()
    monkeypatch.setattr(bundle.os, "geteuid", lambda: 10001)
    original_open = Path.open

    def deny_blob(path, *args, **kwargs):
        if path == blob:
            raise PermissionError("Model blob is unreadable")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", deny_blob)
    with pytest.raises(PermissionError, match="unreadable"):
        bundle.check_runtime()


def test_bundle_dockerfile_owns_model_and_checks_as_nonroot():
    dockerfile = Path(bundle.__file__).with_name("Dockerfile.bundle").read_text(encoding="utf-8")
    assert "install -d -o 10001 -g 10001 -m 0755 /opt/ollama /opt/ollama/models" in dockerfile
    assert "COPY --from=model_store --chown=10001:10001 / /opt/ollama/models/" in dockerfile
    assert "OLLAMA_MODELS=/tmp/ollama-runtime/models" in dockerfile
    assert "HOME=/tmp/ollama-runtime/home" in dockerfile
    assert "OLLAMA_NOPRUNE=1" in dockerfile
    assert dockerfile.index("USER 10001:10001") < dockerfile.index("--check-runtime")


def test_runtime_stages_metadata_without_copying_or_modifying_weights(monkeypatch, tmp_path, model_links):
    root = tmp_path / "bundle"
    make_store(root, monkeypatch)
    runtime = tmp_path / "runtime"
    monkeypatch.setattr(bundle, "MODEL_ROOT", root)
    monkeypatch.setattr(bundle, "RUNTIME_ROOT", runtime)
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    bundle.prepare_runtime_model_store()
    bundle.prepare_runtime_model_store()
    manifest = bundle.checked_manifest(root)
    weight = manifest["layers"][1]["digest"].replace(":", "-")
    link = runtime / "models" / "blobs" / weight
    assert link.is_symlink()
    assert link.readlink() == root / "blobs" / weight
    assert (runtime / "models" / bundle.MANIFEST).read_bytes() == before[bundle.MANIFEST]
    assert (runtime / "models" / "manifests-v2").is_dir()
    (runtime / "models" / "manifests-v2" / "runtime-metadata").write_bytes(b"new")
    assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == before


def test_runtime_rejects_conflicting_metadata(monkeypatch, tmp_path, model_links):
    root = tmp_path / "bundle"
    make_store(root, monkeypatch)
    runtime = tmp_path / "runtime"
    monkeypatch.setattr(bundle, "MODEL_ROOT", root)
    monkeypatch.setattr(bundle, "RUNTIME_ROOT", runtime)
    bundle.prepare_runtime_model_store()
    (runtime / "models" / bundle.MANIFEST).write_bytes(b"conflict")
    with pytest.raises(ValueError, match="Conflicting runtime model metadata"):
        bundle.prepare_runtime_model_store()


def test_supervisor_cleans_up_if_model_load_fails(monkeypatch):
    started = []
    cleaned = []
    monkeypatch.setattr(bundle, "check_runtime", lambda: None)
    monkeypatch.setattr(bundle.signal, "signal", lambda *_args: None)
    monkeypatch.setattr(bundle, "wait_for_server", lambda *_args: None)

    def fail_load(*_args):
        raise RuntimeError("Model failed")

    def start(args, **kwargs):
        assert kwargs["start_new_session"]
        process = object()
        started.append((args, process))
        return process

    monkeypatch.setattr(bundle.subprocess, "Popen", start)
    monkeypatch.setattr(bundle, "wait_for_load", fail_load)
    monkeypatch.setattr(bundle, "stop_processes", lambda processes: cleaned.extend(processes))
    assert bundle.supervise() == 1
    assert len(started) == 2
    assert cleaned == [process for _args, process in started]


def test_supervisor_starts_agent_only_after_model_load(monkeypatch):
    events = []
    monkeypatch.setattr(bundle, "check_runtime", lambda: None)
    monkeypatch.setattr(bundle.signal, "signal", lambda *_args: None)
    monkeypatch.setattr(bundle, "wait_for_server", lambda *_args: events.append("server ready"))
    monkeypatch.setattr(bundle, "wait_for_load", lambda *_args: events.append("model ready"))

    class Process:
        def poll(self):
            return 1

    def start(args, **_kwargs):
        events.append(args)
        return Process()

    monkeypatch.setattr(bundle.subprocess, "Popen", start)
    monkeypatch.setattr(bundle, "stop_processes", lambda processes: events.append(("cleanup", len(processes))))
    assert bundle.supervise() == 1
    assert events[0] == ["/bin/ollama", "serve"]
    assert events[1] == "server ready"
    assert events[3] == "model ready"
    assert "uvicorn" in events[4]
    assert events[5] == ("cleanup", 2)
