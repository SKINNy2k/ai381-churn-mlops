"""Measure a running Lab 6 Compose deployment. Print a JSON report to stdout."""

import argparse
import json
import math
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def command(args: list[str]) -> str:
    result = subprocess.run(args, capture_output=True, text=True, check=True, timeout=300)
    return result.stdout.strip()


def request_json(url: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def timed_request(url: str, payload: dict | None = None) -> tuple[dict, float]:
    start = time.perf_counter()
    result = request_json(url, payload)
    return result, round(time.perf_counter() - start, 4)


def summarize(seconds: list[float]) -> dict:
    ordered = sorted(seconds)
    return {
        "count": len(ordered),
        "mean_seconds": round(statistics.mean(ordered), 4),
        "p95_seconds": ordered[math.ceil(0.95 * len(ordered)) - 1],
        "max_seconds": ordered[-1],
    }


def compose_command(gpu: bool, churn: bool) -> list[str]:
    args = ["docker", "compose", "-f", str(ROOT / "compose.yaml")]
    if gpu:
        args += ["-f", str(ROOT / "compose.gpu.yaml")]
    if churn:
        args += ["--profile", "churn"]
    return args


def docker_snapshot(compose: list[str]) -> list[dict]:
    ids = command([*compose, "ps", "-q"]).splitlines()
    snapshots = []
    for container in ids:
        name = command(["docker", "inspect", "--format", "{{.Name}}", container]).lstrip("/")
        image = command(["docker", "inspect", "--format", "{{.Image}}", container])
        size = int(command(["docker", "image", "inspect", "--format", "{{.Size}}", image]))
        stats = json.loads(command(["docker", "stats", "--no-stream", "--format", "{{json .}}", container]))
        snapshots.append(
            {"container": name, "image_bytes": size, "memory": stats.get("MemUsage"), "cpu": stats.get("CPUPerc")}
        )
    return snapshots


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18080")
    parser.add_argument("--requests", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--docker-stats", action="store_true", help="Include current container memory and image sizes")
    parser.add_argument("--start", action="store_true", help="Time Compose up using already available images")
    parser.add_argument("--gpu", action="store_true", help="Use the GPU Compose override")
    parser.add_argument("--churn", action="store_true", help="Include the churn profile in Compose commands")
    args = parser.parse_args()
    if not 1 <= args.requests <= 100 or not 0 <= args.warmup <= 10:
        parser.error("requests must be 1–100 and warmup must be 0–10")

    compose = compose_command(args.gpu, args.churn)
    report = {}
    try:
        if args.start:
            start = time.perf_counter()
            command([*compose, "up", "-d", "--wait", "--no-build", "--pull", "never"])
            report["compose_up_seconds"] = round(time.perf_counter() - start, 4)
        base = args.url.rstrip("/")
        health, elapsed = timed_request(base + "/health")
        if health.get("status") != "ok" or not health.get("model_configured"):
            raise ValueError("Agent health did not report a configured model")
        report["health_seconds"] = elapsed
        payload = {"message": "Explain customer churn in two sentences."}
        warmups = []
        samples = []
        for index in range(args.warmup + args.requests):
            response, elapsed = timed_request(base + "/chat", payload)
            if not response.get("answer"):
                raise ValueError("Chat response did not contain an answer")
            (warmups if index < args.warmup else samples).append(elapsed)
        report["warmup_seconds"] = warmups
        report["chat_seconds"] = summarize(samples)
        if args.docker_stats:
            report["containers"] = docker_snapshot(compose)
    except (OSError, ValueError, urllib.error.URLError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Benchmark failed: {type(exc).__name__}") from exc
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
