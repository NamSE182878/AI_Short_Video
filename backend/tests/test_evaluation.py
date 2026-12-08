"""Tests for roadmap Q.1: quality measurement on the fixed idea set (core logic, the use case with
the fake-model `ci` profile, and the CLI). No model, GPU or network; the full stage is e2e."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shortvid import cli, services
from shortvid.core import evaluation, storage

ROOT = Path(__file__).resolve().parents[2]


def script_result(number: int, ok: bool = True, error_pct: float = 10.0, **extra) -> dict:
    return {
        "number": number,
        "idea": f"ý tưởng {number}",
        "repeat": 1,
        "error": None,
        "elapsed_s": 20.0,
        "script": {
            "ok": ok,
            "warnings": 1,
            "length_error_pct": error_pct,
            "attempts": 1 if ok else 3,
        },
        "video": None,
        **extra,
    }


def loaded(run_id: str, results: list[dict], scores: dict | None = None, **meta) -> dict:
    scores = scores or {}
    return {
        "run_id": run_id,
        "stage": "script",
        "llm": "qwen3",
        "profile": "standard",
        **meta,
        "summary": evaluation.summarize(results, scores),
        "per_idea": evaluation.per_idea(results, scores),
    }


# ------------------------------------------------------------------ core


def test_shipped_idea_set_has_ten_valid_ideas():
    ideas = evaluation.load_ideas(ROOT / "configs" / "eval" / "ideas.toml")
    assert len(ideas) >= 10
    assert [i.number for i in ideas] == list(range(1, len(ideas) + 1))
    templates = {p.stem for p in (ROOT / "configs" / "templates").glob("*.toml")}
    assert {i.template for i in ideas} <= templates
    assert all(i.target_seconds and i.target_seconds > 0 for i in ideas)


def test_load_ideas_rejects_bad_files(tmp_path: Path):
    path = tmp_path / "ideas.toml"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="at least one"):
        evaluation.load_ideas(path)
    path.write_text('[[ideas]]\nidea = "  "\n', encoding="utf-8")
    with pytest.raises(ValueError, match="no text"):
        evaluation.load_ideas(path)
    path.write_text('[[ideas]]\nidea = "a"\ntarget_seconds = -5\n', encoding="utf-8")
    with pytest.raises(ValueError, match="positive"):
        evaluation.load_ideas(path)


def test_script_metrics_counts_issues_and_length_error():
    check = {
        "ok": False,
        "words": 100,
        "estimated_seconds": 36.0,
        "target_seconds": 45,
        "issues": [
            {"code": "too_short", "blocking": True},
            {"code": "long_sentence", "blocking": False},
            {"code": "long_sentence", "blocking": False},
        ],
    }
    m = evaluation.script_metrics(check, [{}, {}, {}], {"elapsed_s": 12.5}, scenes=5)
    assert m["ok"] is False
    assert (m["blocking"], m["warnings"], m["attempts"], m["scenes"]) == (1, 2, 3, 5)
    assert m["issue_codes"] == ["long_sentence", "too_short"]
    assert m["length_error_pct"] == 20.0
    assert m["elapsed_s"] == 12.5


def test_video_metrics():
    m = evaluation.video_metrics(
        {"duration_s": 33.0},
        30,
        ["dùng ảnh tạm"],
        [{"id": "script", "elapsed_s": 3.0}, {"id": "video", "elapsed_s": 9.5}],
        {"label": "commercial"},
    )
    assert m["length_error_pct"] == 10.0
    assert m["warnings"] == 1
    assert m["step_seconds"] == {"script": 3.0, "video": 9.5}
    assert m["rights_label"] == "commercial"


def test_summarize_counts_errors_as_not_passing_and_skips_unscored():
    results = [
        script_result(1, ok=True, error_pct=10.0),
        script_result(2, ok=False, error_pct=30.0),
        {**script_result(3), "error": "OllamaError: down", "script": None},
    ]
    scores = {1: {"score": 4}, 2: {"score": 0}, 3: {"score": 2}}
    s = evaluation.summarize(results, scores)
    assert s["items"] == 3 and s["errors"] == 1
    assert s["pass_rate"] == pytest.approx(33.3)
    assert s["length_error_pct"] == 20.0
    assert s["attempts"] == 2.0
    assert s["score"] == 3.0 and s["scored"] == 2
    assert s["video_error_pct"] is None


def test_per_idea_averages_repeats():
    results = [
        script_result(1, ok=True, error_pct=10.0),
        {**script_result(1, ok=False, error_pct=30.0), "repeat": 2},
    ]
    view = evaluation.per_idea(results, {1: {"score": 5}})
    assert view[1]["runs"] == 2
    assert view[1]["passed"] == 50.0
    assert view[1]["length_error_pct"] == 20.0
    assert view[1]["score"] == 5


def test_compare_marks_better_worse_and_same():
    base = loaded("A", [script_result(1, error_pct=20.0), script_result(2, ok=False)])
    new = loaded(
        "B",
        [script_result(1, error_pct=5.0), script_result(2, ok=True, elapsed_s=40.0)],
        llm="qwen3.5",
    )
    result = evaluation.compare(base, new)
    rows = {r["key"]: r for r in result["rows"]}
    assert rows["pass_rate"]["verdict"] == "better"  # 50% -> 100%
    assert rows["length_error_pct"]["verdict"] == "better"  # 15 -> 7.5
    assert rows["attempts"]["verdict"] == "better"
    assert rows["elapsed_s"]["verdict"] == "worse"  # 20 -> 30 s
    assert rows["warnings"]["verdict"] == "same"
    assert rows["score"]["verdict"] == "na"
    assert result["ideas"][0]["verdict"] == "better"
    assert any("model" in n for n in result["notes"])
    lines = "\n".join(evaluation.format_compare(result))
    assert "↑ tốt hơn" in lines and "↓ kém đi" in lines


def test_compare_skips_ideas_that_changed():
    base = loaded("A", [script_result(1)])
    new_results = [script_result(1), script_result(2)]
    new_results[0]["idea"] = "ý tưởng khác"
    result = evaluation.compare(base, loaded("B", new_results))
    assert result["ideas"] == []
    assert any("0/2" in n for n in result["notes"])


def test_scores_template_round_trips_and_validates():
    ideas = [evaluation.EvalIdea(1, 'Mẹo "ngủ" ngon\\'), evaluation.EvalIdea(2, "Bánh chưng")]
    text = evaluation.scores_template(ideas)
    parsed = evaluation.parse_scores(text)
    assert parsed == {1: {"score": 0, "note": ""}, 2: {"score": 0, "note": ""}}
    with pytest.raises(ValueError, match="0..5"):
        evaluation.parse_scores("[[ideas]]\nnumber = 1\nscore = 9\n")
    with pytest.raises(ValueError, match="number"):
        evaluation.parse_scores('[[ideas]]\nnumber = "x"\n')


def test_format_summary_hides_missing_metrics():
    s = evaluation.summarize([script_result(1)], {})
    text = "\n".join(evaluation.format_summary(s))
    assert "Kịch bản đạt kiểm tra" in text
    assert "Điểm chấm tay" not in text and "Độ dài video" not in text


# ------------------------------------------------------------------ use case (fake models)


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    return services.Workspace.open("ci", root=ROOT)


def test_run_eval_scripts_saves_report_and_keeps_jobs_out_of_history(ws: services.Workspace):
    seen = []
    run = services.run_eval(ws, limit=3, label="mốc đầu", on_item=lambda d, t, i: seen.append(d))
    assert seen == [1, 2, 3]
    assert run["finished"] and run["stage"] == "script" and run["label"] == "mốc đầu"
    assert run["profile"] == "ci" and run["llm"] == "fake-llm (fake)"
    assert run["summary"]["items"] == 3 and run["summary"]["errors"] == 0
    assert run["summary"]["pass_rate"] == 100.0
    item = run["results"][0]
    assert item["script"]["scenes"] >= 3 and item["script"]["length_error_pct"] is not None
    folder = run["folder"]
    assert (folder / "report.json").is_file() and (folder / "scores.toml").is_file()
    assert (folder / "jobs" / item["job_id"] / "script.json").is_file()
    assert ws.store.list() == []  # eval jobs never show up in the normal history


def test_run_eval_records_a_failing_idea_and_goes_on(ws, monkeypatch):
    real = services.generate_script

    def flaky(sub, idea, *args, **kwargs):
        if "bầu trời" in idea:
            raise RuntimeError("model crashed")
        return real(sub, idea, *args, **kwargs)

    monkeypatch.setattr(services, "generate_script", flaky)
    run = services.run_eval(ws, limit=3)
    errors = [r for r in run["results"] if r["error"]]
    assert len(errors) == 1 and "model crashed" in errors[0]["error"]
    assert run["summary"]["errors"] == 1 and run["summary"]["pass_rate"] == pytest.approx(66.7)


def test_scores_compare_and_previous_run(ws):
    first = services.run_eval(ws, limit=2)
    second = services.run_eval(ws, limit=2, repeat=2)
    assert len(second["results"]) == 4
    assert services.previous_eval_run(ws, second["run_id"]) == first["run_id"]
    assert services.previous_eval_run(ws, first["run_id"]) is None
    (second["folder"] / "scores.toml").write_text(
        "[[ideas]]\nnumber = 1\nscore = 4\n[[ideas]]\nnumber = 2\nscore = 5\n", encoding="utf-8"
    )
    reloaded = services.load_eval_run(ws, second["run_id"])
    assert reloaded["summary"]["score"] == 4.5
    result = services.compare_eval_runs(ws, first["run_id"])  # new = latest
    assert result["new"] == second["run_id"] and len(result["ideas"]) == 2
    assert [r["run_id"] for r in services.list_eval_runs(ws)] == [
        second["run_id"],
        first["run_id"],
    ]


def test_run_eval_rejects_bad_arguments(ws):
    with pytest.raises(ValueError, match="stage"):
        services.run_eval(ws, stage="video")
    with pytest.raises(ValueError, match="repeat"):
        services.run_eval(ws, repeat=0)
    with pytest.raises(FileNotFoundError):
        services.load_eval_run(ws, "../jobs")


def test_cli_eval_run_list_and_compare(ws, capsys):
    assert cli.main(["eval", "--profile", "ci", "--limit", "2", "--label", "trước"]) == 0
    out = capsys.readouterr().out
    assert "[2/2]" in out and "lần đo đầu tiên" in out and "scores.toml" in out
    assert cli.main(["eval", "--profile", "ci", "--limit", "2"]) == 0
    out = capsys.readouterr().out
    assert "So sánh" in out and "Tổng:" in out
    assert cli.main(["eval", "--profile", "ci", "--list"]) == 0
    listed = capsys.readouterr().out.strip().splitlines()
    assert len(listed) == 2 and "trước" in listed[1]
    first = listed[1].split()[0]
    assert cli.main(["eval", "--profile", "ci", "--compare", first]) == 0
    assert "So sánh" in capsys.readouterr().out
    assert cli.main(["eval", "--profile", "ci", "--compare", "nope"]) == 1


@pytest.mark.e2e
def test_run_eval_full_stage_makes_videos(ws):
    from test_e2e import _ffmpeg_ready

    if not _ffmpeg_ready():
        pytest.skip("FFmpeg not installed")
    run = services.run_eval(
        ws, stage="full", limit=1, options=services.MakeOptions(quality="preview")
    )
    item = run["results"][0]
    assert item["error"] is None, item["error"]
    assert item["video"]["duration_s"] > 0
    assert item["video"]["rights_label"] == "test"
    assert set(item["video"]["step_seconds"]) == {"script", "tts", "subtitles", "images", "video"}
    assert run["summary"]["video_error_pct"] is not None
    saved = json.loads((run["folder"] / "report.json").read_text(encoding="utf-8"))
    assert saved["finished"] is True
