"""Best-effort, opt-in MLflow spans containing only safe metadata."""

import logging
import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path

LOGGER = logging.getLogger(__name__)


class TraceSpan:
    """Keep telemetry failures out of the request path."""

    def __init__(self, span=None):
        self._span = span

    def _call(self, method, value):
        if self._span is not None:
            try:
                getattr(self._span, method)(value)
            except Exception:
                LOGGER.warning("Could not update an MLflow span")

    def outputs(self, values: dict):
        self._call("set_outputs", values)

    def error(self):
        # Exception messages and tracebacks can contain request data.
        self._call("set_status", "ERROR")


class Tracer:
    def __init__(self, enabled: bool = False, backend=None):
        self.enabled = enabled
        self._backend = backend
        self._lock = threading.Lock()
        self._retry_after = 0.0

    @classmethod
    def from_env(cls):
        return cls(enabled=os.getenv("LLM_TRACING_ENABLED", "").lower() in {"1", "true", "yes"})

    def _get_backend(self):
        if not self.enabled:
            return None
        if self._backend is not None:
            return self._backend
        with self._lock:
            if self._backend is not None:
                return self._backend
            if time.monotonic() < self._retry_after:
                return None
            try:
                import mlflow

                uri = os.getenv("MLFLOW_TRACKING_URI")
                if not uri:
                    directory = Path.cwd() / "mlruns"
                    directory.mkdir(parents=True, exist_ok=True)
                    uri = f"sqlite:///{(directory / 'llm-traces.db').as_posix()}"
                # Bound connection retries when a development server is unavailable.
                os.environ.setdefault("MLFLOW_HTTP_REQUEST_MAX_RETRIES", "0")
                os.environ.setdefault("MLFLOW_HTTP_REQUEST_TIMEOUT", "3")
                mlflow.set_tracking_uri(uri)
                experiment_id = os.getenv("MLFLOW_EXPERIMENT_ID")
                if experiment_id:
                    mlflow.set_experiment(experiment_id=experiment_id)
                else:
                    mlflow.set_experiment(os.getenv("MLFLOW_EXPERIMENT_NAME", "ai381-lab6-agent"))
                self._backend = mlflow
            except Exception:
                self._retry_after = time.monotonic() + 30
                LOGGER.warning("MLflow tracing unavailable; continuing without traces")
        return self._backend

    @contextmanager
    def span(self, name: str, span_type: str, inputs: dict):
        manager = None
        live = None
        backend = self._get_backend()
        if backend is not None:
            try:
                manager = backend.start_span(name=name, span_type=span_type)
                live = manager.__enter__()
            except Exception:
                manager = None
                LOGGER.warning("Could not start an MLflow span")
        handle = TraceSpan(live)
        handle._call("set_inputs", inputs)
        try:
            yield handle
        except BaseException:
            handle.error()
            raise
        finally:
            if manager is not None:
                try:
                    # Never pass application exceptions to MLflow for automatic logging.
                    manager.__exit__(None, None, None)
                except Exception:
                    LOGGER.warning("Could not finish an MLflow span")
