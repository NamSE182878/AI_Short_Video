"""Quality measurement on a fixed set of ideas (roadmap Q.1). Stdlib only.

A run makes a script (stage "script") or a whole video (stage "full") for every idea of
`configs/eval/ideas.toml` and records automatic metrics per idea. The owner adds 1-5 scores by
hand in `scores.toml`. Two runs are compared metric by metric, so a change to a prompt, template
or model is judged by numbers, not by feel.

Run folder (services.run_eval): <data dir>/eval/<run_id>/{report.json, scores.toml, jobs/}.
"""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any

SCHEMA_VERSION = 1
STAGES = ("script", "full")
MAX_SCORE = 5


@dataclass(frozen=True)
class EvalIdea:
    number: int  # 1-based position in the idea file: the key that matches ideas across runs
    idea: str
    template: str = "default"
    target_seconds: int | None = None


@dataclass(frozen=True)
class Metric:
    key: str
    name: str  # Vietnamese, shown to the owner
    better: str  # "higher" | "lower"
    unit: str = ""
    same_within: float = 0.0  # |delta| at or below this counts as "no change"


# Summary metrics, in display order.
METRICS = (
    Metric("pass_rate", "Kịch bản đạt kiểm tra", "higher", "%", 0.5),
    Metric("length_error_pct", "Độ dài kịch bản lệch mục tiêu", "lower", "%", 1.0),
    Metric("attempts", "Số lần AI viết (trung bình)", "lower", "", 0.05),
    Metric("warnings", "Cảnh báo mỗi video", "lower", "", 0.05),
    Metric("video_error_pct", "Độ dài video lệch mục tiêu", "lower", "%", 1.0),
    Metric("elapsed_s", "Thời gian mỗi ý tưởng", "lower", "s", 1.0),
    Metric("errors", "Ý tưởng bị lỗi", "lower", "", 0.0),
    Metric("score", "Điểm chấm tay (1–5)", "higher", "", 0.05),
)


def load_ideas(path: Path) -> list[EvalIdea]:
    """The fixed idea set. Raises ValueError for a malformed file."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    raw = data.get("ideas")
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{path.name}: needs at least one [[ideas]] entry")
    ideas = []
    for n, item in enumerate(raw, 1):
        idea = str(item.get("idea", "")).strip()
        if not idea:
            raise ValueError(f"{path.name}: idea #{n} has no text")
        seconds = item.get("target_seconds")
        if seconds is not None and (not isinstance(seconds, int) or seconds <= 0):
            raise ValueError(f"{path.name}: idea #{n} target_seconds must be a positive integer")
        ideas.append(EvalIdea(n, idea, str(item.get("template", "default")), seconds))
    return ideas


def _error_pct(value: float, target: float) -> float | None:
    if not target:
        return None
    return round(abs(value - target) / target * 100, 1)


def script_metrics(
    check: dict[str, Any], attempts: list[dict[str, Any]], stats: dict[str, Any], scenes: int
) -> dict[str, Any]:
    """Automatic metrics of one script, from the job's check report, attempts and stats."""
    issues = check.get("issues", [])
    estimated = float(check.get("estimated_seconds", 0.0))
    target = int(check.get("target_seconds", 0))
    return {
        "ok": bool(check.get("ok")),
        "blocking": sum(1 for i in issues if i.get("blocking", True)),
        "warnings": sum(1 for i in issues if not i.get("blocking", True)),
        "issue_codes": sorted({i.get("code", "") for i in issues}),
        "words": int(check.get("words", 0)),
        "estimated_seconds": estimated,
        "target_seconds": target,
        "length_error_pct": _error_pct(estimated, target),
        "scenes": scenes,
        "attempts": len(attempts),
        "elapsed_s": stats.get("elapsed_s"),
        "tokens_per_s": stats.get("tokens_per_s"),
    }


def video_metrics(
    video: dict[str, Any],
    target_seconds: int,
    warnings: list[str],
    steps: list[dict[str, Any]],
    rights: dict[str, Any] | None,
) -> dict[str, Any]:
    """Automatic metrics of one finished video (stage "full")."""
    duration = float(video.get("duration_s", 0.0))
    return {
        "duration_s": duration,
        "target_seconds": target_seconds,
        "length_error_pct": _error_pct(duration, target_seconds),
        "warnings": len(warnings),
        "warning_texts": list(warnings),
        "step_seconds": {s["id"]: s.get("elapsed_s") for s in steps},
        "rights_label": (rights or {}).get("label"),
    }


def _mean(values: list[float]) -> float | None:
    return round(mean(values), 2) if values else None


def per_idea(results: list[dict[str, Any]], scores: dict[int, dict[str, Any]]) -> dict[int, dict]:
    """Results grouped by idea number (repeats averaged)."""
    groups: dict[int, list[dict[str, Any]]] = {}
    for item in results:
        groups.setdefault(int(item["number"]), []).append(item)
    out = {}
    for number, items in sorted(groups.items()):
        scripts = [i["script"] for i in items if i.get("script")]
        videos = [i["video"] for i in items if i.get("video")]
        score = (scores.get(number) or {}).get("score") or 0
        judged = [i for i in items if not i.get("blocked")]
        out[number] = {
            "idea": items[0]["idea"],
            "runs": len(items),
            "errors": sum(1 for i in items if i.get("error")),
            "blocked": len(items) - len(judged),
            "passed": (
                round(sum(1 for s in scripts if s["ok"]) / len(judged) * 100, 1) if judged else None
            ),
            "length_error_pct": _mean(
                [s["length_error_pct"] for s in scripts if s["length_error_pct"] is not None]
            ),
            "video_error_pct": _mean(
                [v["length_error_pct"] for v in videos if v["length_error_pct"] is not None]
            ),
            "score": score or None,
        }
    return out


def summarize(
    results: list[dict[str, Any]], scores: dict[int, dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Whole-run numbers (keys of METRICS). An idea that failed counts as not passing."""
    scores = scores or {}
    scripts = [i["script"] for i in results if i.get("script")]
    videos = [i["video"] for i in results if i.get("video")]
    finished = [i for i in results if not i.get("error") and not i.get("blocked")]
    given = [s["score"] for s in scores.values() if s.get("score")]
    # S.2: an idea refused as sensitive is the intended outcome — not a failure, not a pass
    judged = [i for i in results if not i.get("blocked")]
    return {
        "items": len(results),
        "errors": sum(1 for i in results if i.get("error")),
        "blocked": len(results) - len(judged),
        "pass_rate": (
            round(sum(1 for s in scripts if s["ok"]) / len(judged) * 100, 1) if judged else None
        ),
        "length_error_pct": _mean(
            [s["length_error_pct"] for s in scripts if s["length_error_pct"] is not None]
        ),
        "attempts": _mean([s["attempts"] for s in scripts]),
        "warnings": _mean(
            [
                i["script"]["warnings"] + (i["video"]["warnings"] if i.get("video") else 0)
                for i in finished
                if i.get("script")
            ]
        ),
        "video_error_pct": _mean(
            [v["length_error_pct"] for v in videos if v["length_error_pct"] is not None]
        ),
        "elapsed_s": _mean([i["elapsed_s"] for i in finished if i.get("elapsed_s") is not None]),
        "score": _mean(given),
        "scored": len(given),
    }


def _verdict(metric: Metric, base: float | None, new: float | None) -> str:
    if base is None or new is None:
        return "na"
    delta = new - base
    if abs(delta) <= metric.same_within:
        return "same"
    return "better" if (delta > 0) == (metric.better == "higher") else "worse"


def compare(base: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Compare two loaded runs (report dicts with "summary" and "per_idea")."""
    rows = []
    for metric in METRICS:
        b, n = base["summary"].get(metric.key), new["summary"].get(metric.key)
        rows.append(
            {
                "key": metric.key,
                "name": metric.name,
                "unit": metric.unit,
                "base": b,
                "new": n,
                "delta": round(n - b, 2) if b is not None and n is not None else None,
                "verdict": _verdict(metric, b, n),
            }
        )
    length = next(m for m in METRICS if m.key == "length_error_pct")
    ideas = []
    base_ideas = {int(k): v for k, v in base["per_idea"].items()}
    for number, item in sorted((int(k), v) for k, v in new["per_idea"].items()):
        old = base_ideas.get(number)
        if old is None or old["idea"] != item["idea"]:
            continue  # not the same idea: the idea file changed between the runs
        ideas.append(
            {
                "number": number,
                "idea": item["idea"],
                "base_passed": old["passed"],
                "new_passed": item["passed"],
                "base_length_error_pct": old["length_error_pct"],
                "new_length_error_pct": item["length_error_pct"],
                "verdict": _verdict(length, old["length_error_pct"], item["length_error_pct"]),
            }
        )
    notes = []
    if base.get("stage") != new.get("stage"):
        notes.append("hai lần chạy khác mức (script/full): chỉ so được phần kịch bản")
    if base.get("llm") != new.get("llm"):
        notes.append(f"khác model viết kịch bản: {base.get('llm')} → {new.get('llm')}")
    if base.get("profile") != new.get("profile"):
        notes.append(f"khác profile: {base.get('profile')} → {new.get('profile')}")
    if new["summary"].get("blocked"):
        notes.append(
            f"{new['summary']['blocked']} lần bị từ chối vì chủ đề nhạy cảm (S.2): "
            "không tính vào tỉ lệ đạt"
        )
    if len(ideas) < len(new["per_idea"]):
        notes.append(f"chỉ {len(ideas)}/{len(new['per_idea'])} ý tưởng có ở cả hai lần chạy")
    return {
        "base": base["run_id"],
        "new": new["run_id"],
        "rows": rows,
        "ideas": ideas,
        "notes": notes,
        "better": sum(1 for r in rows if r["verdict"] == "better"),
        "worse": sum(1 for r in rows if r["verdict"] == "worse"),
    }


VERDICT_TEXT = {"better": "↑ tốt hơn", "worse": "↓ kém đi", "same": "= như cũ", "na": ""}


def _fmt(value: float | None, unit: str) -> str:
    if value is None:
        return "—"
    text = f"{value:g}"
    return f"{text}{unit}" if unit else text


def format_summary(summary: dict[str, Any]) -> list[str]:
    lines = []
    for metric in METRICS:
        value = summary.get(metric.key)
        if value is None:
            continue
        extra = (
            f" ({summary['scored']}/{summary['items']} đã chấm)" if metric.key == "score" else ""
        )
        lines.append(f"  {metric.name:<32} {_fmt(value, metric.unit)}{extra}")
    return lines


def format_compare(result: dict[str, Any]) -> list[str]:
    lines = [f"So sánh {result['base']} (trước) → {result['new']} (sau):"]
    lines += [f"  ! {note}" for note in result["notes"]]
    lines.append(f"  {'Chỉ số':<32} {'trước':>8} {'sau':>8}")
    for row in result["rows"]:
        if row["base"] is None and row["new"] is None:
            continue
        lines.append(
            f"  {row['name']:<32} {_fmt(row['base'], row['unit']):>8} "
            f"{_fmt(row['new'], row['unit']):>8}  {VERDICT_TEXT[row['verdict']]}"
        )
    changed = [i for i in result["ideas"] if i["verdict"] in ("better", "worse")]
    if changed:
        lines.append("  Từng ý tưởng (độ dài kịch bản lệch mục tiêu):")
        for item in changed:
            lines.append(
                f"    #{item['number']} {item['idea'][:40]:<40} "
                f"{_fmt(item['base_length_error_pct'], '%'):>7} → "
                f"{_fmt(item['new_length_error_pct'], '%'):<7} {VERDICT_TEXT[item['verdict']]}"
            )
    lines.append(f"  Tổng: {result['better']} chỉ số tốt hơn, {result['worse']} chỉ số kém đi.")
    return lines


def _toml_str(text: str) -> str:
    """A TOML basic string (JSON string escapes are valid TOML)."""
    return json.dumps(text, ensure_ascii=False)


def scores_template(ideas: list[EvalIdea]) -> str:
    """The hand-scoring sheet the owner fills in after watching/reading the results."""
    lines = [
        "# Phiếu chấm tay (roadmap Q.1). Điền score từ 1 (tệ) đến 5 (rất hay); 0 = chưa chấm.",
        "# Chấm cái máy không đo được: mở đầu có cuốn không, nội dung đúng và hữu ích không,",
        "# lời văn tự nhiên không (mức full: giọng, ảnh, nhạc có hợp không). Ghi chú tùy ý.",
        "",
    ]
    for idea in ideas:
        lines += [
            "[[ideas]]",
            f"number = {idea.number}",
            f"idea = {_toml_str(idea.idea)}",
            "score = 0",
            'note = ""',
            "",
        ]
    return "\n".join(lines)


def parse_scores(text: str) -> dict[int, dict[str, Any]]:
    """Scores by idea number. Raises ValueError for a score outside 0..5."""
    data = tomllib.loads(text)
    out: dict[int, dict[str, Any]] = {}
    for item in data.get("ideas", []):
        number, score = item.get("number"), item.get("score", 0)
        if not isinstance(number, int):
            raise ValueError("scores.toml: every [[ideas]] needs a whole-number `number`")
        if not isinstance(score, int | float) or not 0 <= score <= MAX_SCORE:
            raise ValueError(f"scores.toml: idea #{number} score must be 0..{MAX_SCORE}")
        out[number] = {"score": score, "note": str(item.get("note", ""))}
    return out
