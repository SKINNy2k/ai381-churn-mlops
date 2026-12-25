"""Verify the bundled Qwen model and supervise Ollama and the agent on Linux."""

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

MODEL = "qwen3:1.7b"
MANIFEST = Path("manifests/registry.ollama.ai/library/qwen3/1.7b")
MANIFEST_SHA256 = "0f45bae8cd2fec097cf09b400b078cf42388a1f5702f4058d2d6d641a09db46d"
DIGEST = re.compile(r"sha256:([a-f0-9]{64})")
OLLAMA_URL = "http://127.0.0.1:11434"
MODEL_ROOT = Path("/opt/ollama/models")
RUNTIME_ROOT = Path("/tmp/ollama-runtime")
MODEL_MEDIA_TYPE = "application/vnd.ollama.image.model"
MAX_METADATA_BYTES = 16 * 1024 * 1024


def checked_manifest(root: Path) -> dict:
    raw = (root / MANIFEST).read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Bundled model manifest does not match the pinned Qwen manifest")
    return json.loads(raw)


def configure_runtime() -> None:
    """Keep Ollama's mutable state, including its model index, in tmpfs."""
    directories = {
        "HOME": "home",
        "TMPDIR": "tmp",
        "XDG_CACHE_HOME": "cache",
        "XDG_CONFIG_HOME": "config",
        "XDG_DATA_HOME": "data",
        "XDG_STATE_HOME": "state",
    }
    for variable, name in directories.items():
        directory = RUNTIME_ROOT / name
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Fail before starting Ollama if the runtime mount is not writable.
        with tempfile.TemporaryFile(dir=directory):
            pass
        os.environ[variable] = str(directory)
    os.environ["OLLAMA_MODELS"] = str(RUNTIME_ROOT / "models")
    os.environ["OLLAMA_NOPRUNE"] = "1"
    os.environ["OLLAMA_HOST"] = "127.0.0.1:11434"
    os.environ["OLLAMA_BASE_URL"] = OLLAMA_URL


def stage_file(path: Path, data: bytes) -> None:
    """Create a runtime metadata file without overwriting existing data."""
    try:
        with path.open("xb") as output:
            output.write(data)
    except FileExistsError:
        if path.is_symlink() or path.read_bytes() != data:
            raise ValueError("Conflicting runtime model metadata") from None


def prepare_runtime_model_store() -> None:
    """Stage a writable index while leaving the bundled model weights in place.

    Ollama creates manifests-v2 and may create blob metadata even for reads.
    A writable store with a link to the immutable weight avoids copying it.
    """
    manifest = checked_manifest(MODEL_ROOT)
    store = RUNTIME_ROOT / "models"
    for directory in (store / "blobs", store / "manifests-v2", (store / MANIFEST).parent):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    for item in [manifest["config"], *manifest["layers"]]:
        match = DIGEST.fullmatch(item.get("digest", ""))
        if not match:
            raise ValueError("Invalid model blob digest")
        name = f"sha256-{match.group(1)}"
        source = MODEL_ROOT / "blobs" / name
        target = store / "blobs" / name
        with source.open("rb") as blob:
            if not blob.read(1):
                raise ValueError("Empty model blob")
            if item.get("mediaType") == MODEL_MEDIA_TYPE:
                try:
                    target.symlink_to(source)
                except FileExistsError:
                    if not target.is_symlink() or target.readlink() != source:
                        raise ValueError("Conflicting runtime model weight") from None
            else:
                blob.seek(0)
                data = blob.read(MAX_METADATA_BYTES + 1)
                if len(data) > MAX_METADATA_BYTES:
                    raise ValueError("Unexpectedly large model metadata")
                if hashlib.sha256(data).hexdigest() != match.group(1):
                    raise ValueError("Model metadata checksum mismatch")
                stage_file(target, data)
    stage_file(store / MANIFEST, (MODEL_ROOT / MANIFEST).read_bytes())


def check_runtime() -> None:
    """Check non-root access and prepare the writable runtime index."""
    if hasattr(os, "geteuid") and os.geteuid() != 10001:
        raise PermissionError("Bundle must run as UID 10001")
    configure_runtime()
    prepare_runtime_model_store()


def verify_model(root: Path, license_out: Path | None = None) -> None:
    """Verify the exact selected store at build time without copying other models."""
    actual = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("Model store must not contain symlinks")
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
    manifest = checked_manifest(root)
    expected = {MANIFEST.as_posix()}
    license_path = None
    for item in [manifest["config"], *manifest["layers"]]:
        match = DIGEST.fullmatch(item.get("digest", ""))
        if not match:
            raise ValueError("Invalid model blob digest")
        relative = Path("blobs") / f"sha256-{match.group(1)}"
        expected.add(relative.as_posix())
        blob = root / relative
        if not blob.is_file():
            raise ValueError("Missing model blob")
        checksum = hashlib.sha256()
        with blob.open("rb") as source:
            while chunk := source.read(1024 * 1024):
                checksum.update(chunk)
        if checksum.hexdigest() != match.group(1):
            raise ValueError("Model blob checksum mismatch")
        if item.get("mediaType") == "application/vnd.ollama.image.license":
            license_path = blob
    if actual != expected:
        raise ValueError("Model store contains unexpected files")
    if license_out is not None:
        if license_path is None:
            raise ValueError("Model license is missing")
        license_out.parent.mkdir(parents=True, exist_ok=True)
        with license_out.open("xb") as output:
            output.write(license_path.read_bytes())


def startup_timeout() -> int:
    value = int(os.getenv("BUNDLE_STARTUP_TIMEOUT_SECONDS", "300"))
    if not 30 <= value <= 900:
        raise ValueError("BUNDLE_STARTUP_TIMEOUT_SECONDS must be between 30 and 900")
    return value


def wait_for_server(process, stop: threading.Event, deadline: float) -> None:
    while not stop.is_set() and time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Ollama exited before becoming ready")
        try:
            with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=2) as response:
                models = json.load(response).get("models", [])
            if any(item.get("name") == MODEL for item in models):
                return
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        stop.wait(0.5)
    raise RuntimeError("Ollama startup interrupted or timed out")


def load_model() -> None:
    payload = json.dumps({"model": MODEL, "prompt": "", "stream": False, "keep_alive": "5m"}).encode()
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate", data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=startup_timeout()) as response:
        result = json.load(response)
    if not result.get("done") or result.get("error"):
        raise RuntimeError("Ollama did not load the bundled model")


def wait_for_load(loader, ollama, stop: threading.Event, deadline: float) -> None:
    while not stop.is_set() and time.monotonic() < deadline:
        if ollama.poll() is not None:
            raise RuntimeError("Ollama exited during model loading")
        code = loader.poll()
        if code is not None:
            if code:
                raise RuntimeError("Bundled model failed to load")
            return
        stop.wait(0.25)
    raise RuntimeError("Model loading interrupted or timed out")


def stop_processes(processes: list) -> None:
    # Each child starts a new session. Signal only process groups we created.
    for process in reversed(processes):
        if process.poll() is not None:
            continue
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 8
    for process in reversed(processes):
        try:
            process.wait(timeout=max(0.1, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=2)


def supervise() -> int:
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda _signum, _frame: stop.set())
    processes = []
    try:
        if os.getenv("OLLAMA_MODEL", MODEL) != MODEL:
            raise ValueError("This bundle supports only the pinned Qwen model")
        check_runtime()
        deadline = time.monotonic() + startup_timeout()

        def start(args):
            process = subprocess.Popen(args, start_new_session=True)
            processes.append(process)
            return process

        ollama = start(["/bin/ollama", "serve"])
        wait_for_server(ollama, stop, deadline)
        loader = start([sys.executable, str(Path(__file__).resolve()), "--load-model"])
        wait_for_load(loader, ollama, stop, deadline)
        processes.remove(loader)
        if stop.is_set():
            return 0
        agent = start([sys.executable, "-m", "uvicorn", "llm.app:app", "--host", "0.0.0.0", "--port", "8080",
                       "--no-access-log"])
        while not stop.wait(0.25):
            if ollama.poll() is not None or agent.poll() is not None:
                raise RuntimeError("A required service exited unexpectedly")
        return 0
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"Bundle startup or supervision failed: {exc}", file=sys.stderr, flush=True)
        return 0 if stop.is_set() else 1
    finally:
        stop_processes(processes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-model", type=Path)
    parser.add_argument("--license-out", type=Path)
    parser.add_argument("--check-runtime", action="store_true")
    parser.add_argument("--load-model", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.check_runtime:
        check_runtime()
        return 0
    if args.verify_model:
        verify_model(args.verify_model, args.license_out)
        return 0
    if args.load_model:
        try:
            load_model()
            return 0
        except (OSError, ValueError, RuntimeError, urllib.error.URLError):
            print("Bundled model could not be loaded", file=sys.stderr)
            return 1
    return supervise()


if __name__ == "__main__":
    raise SystemExit(main())
