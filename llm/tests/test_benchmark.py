from llm.scripts.benchmark import compose_command, summarize


def test_summary_uses_nearest_rank_p95():
    result = summarize([float(i) for i in range(1, 21)])
    assert result == {"count": 20, "mean_seconds": 10.5, "p95_seconds": 19.0, "max_seconds": 20.0}


def test_compose_options_include_gpu_and_churn():
    args = compose_command(gpu=True, churn=True)
    assert any(part.endswith("compose.gpu.yaml") for part in args)
    assert args[-2:] == ["--profile", "churn"]
