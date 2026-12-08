"""Tests for roadmap Q.2: richer script templates — scene plan, banned clichés, key facts,
the prompt built from a template, and accent-free image prompts. No model or network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shortvid import services
from shortvid.core import config, script_check, visuals
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.providers import llm_ollama

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = sorted((ROOT / "configs" / "templates").glob("*.toml"))

SECTIONS = [
    {"name": "Mở đầu", "share": 0.1, "guide": "câu hỏi"},
    {"name": "Nội dung", "share": 0.7, "guide": "mỗi cảnh 1 ý"},
    {"name": "Kết", "share": 0.2},
]


def template(**script) -> dict:
    return {"scene_count": [3, 10], "script": {"sentences_per_scene": 2, **script}}


# ------------------------------------------------------------------ shipped templates


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.stem)
def test_shipped_templates_have_the_q2_fields(path: Path) -> None:
    data = config.load_template(path)
    script = data["script"]
    for key in ("tone", "audience", "hooks", "ending", "rules", "banned_phrases", "sections"):
        assert script.get(key), f"{path.name}: [script] {key} missing"
    shares = [s["share"] for s in script["sections"]]
    assert sum(shares) == pytest.approx(1.0, abs=0.01)
    assert all(s.get("name") and s.get("guide") for s in script["sections"])
    assert data["visuals"].get("rules")
    # banned phrases are matched case-insensitively: keep them lower case and unique
    banned = script["banned_phrases"]
    assert banned == [b.lower() for b in banned] and len(set(banned)) == len(banned)


def test_hook_examples_do_not_leak_the_eval_ideas() -> None:
    """Examples in a template must not be about the fixed eval ideas (Q.1), or the
    measurement rewards copying instead of better writing."""
    from shortvid.core import evaluation

    ideas = evaluation.load_ideas(ROOT / "configs" / "eval" / "ideas.toml")
    keywords = ["bạch đằng", "ngô quyền", "bầu trời", "lãi suất", "phở", "bánh chưng", "đà lạt"]
    keywords = [k for k in keywords if any(k in i.idea.lower() for i in ideas)]
    for path in TEMPLATES:
        script = config.load_template(path)["script"]
        text = " ".join(script.get("hooks", []) + script.get("rules", [])).lower()
        assert not [k for k in keywords if k in text], path.name


# ------------------------------------------------------------------ scene plan


@pytest.mark.parametrize("seconds", [20, 30, 45, 60, 90])
def test_scene_plan_covers_every_scene_once(seconds: int) -> None:
    plan = script_check.scene_plan(template(sections=SECTIONS), seconds)
    assert 3 <= plan.scenes <= 10
    numbers = [n for s in plan.sections for n in range(s.first, s.last + 1)]
    assert numbers == list(range(1, plan.scenes + 1))
    assert all(s.first <= s.last for s in plan.sections)
    assert plan.words == round(seconds * script_check.words_per_second("vi"))


def test_scene_plan_sizes_scenes_for_two_sentences() -> None:
    plan = script_check.scene_plan(template(sections=SECTIONS), 45)
    assert plan.sentences_per_scene == 2
    assert 20 <= plan.words_per_scene <= 30  # two short spoken sentences
    main = plan.sections[1]
    assert main.name == "Nội dung" and main.last - main.first + 1 >= 4


def test_scene_plan_gives_each_section_a_scene_even_when_tiny() -> None:
    sections = [{"name": str(i), "share": s} for i, s in enumerate([0.01, 0.97, 0.01, 0.01])]
    plan = script_check.scene_plan(template(sections=sections), 20)
    assert [s.last - s.first + 1 >= 1 for s in plan.sections] == [True] * 4
    assert plan.scenes >= 4


def test_scene_plan_without_sections_still_counts_scenes() -> None:
    plan = script_check.scene_plan({"scene_count": [5, 8], "script": {}}, 45)
    assert plan.sections == [] and plan.sentences_per_scene is None
    assert 5 <= plan.scenes <= 8


# ------------------------------------------------------------------ banned phrases


def test_banned_phrases_match_whole_words_ignoring_case_and_punctuation() -> None:
    banned = ["bạn có biết", "đừng bỏ lỡ", "tuyệt vời"]
    assert script_check.banned_phrases("Bạn có biết? Trời mưa.", banned) == ["bạn có biết"]
    assert script_check.banned_phrases("ĐỪNG   BỎ LỠ nhé!", banned) == ["đừng bỏ lỡ"]
    assert script_check.banned_phrases("Thật tuyệt vờii", banned) == []
    assert script_check.banned_phrases("Bạn có biếtchuyện", banned) == []
    assert script_check.banned_phrases("anything", ["", "  "]) == []


def test_check_script_blocks_a_banned_phrase() -> None:
    script = Script(
        title="t",
        scenes=[Scene(1, "Bạn có biết cách giữ rau tươi lâu không?", "fridge")],
    )
    tpl = {"scene_count": [1, 3], "script": {"banned_phrases": ["bạn có biết"]}}
    report = script_check.check_script(script, VideoRequest(idea="x", target_seconds=3), tpl)
    issue = next(i for i in report.issues if i.code == "banned_phrase")
    assert issue.blocking and issue.scene == 1 and "bạn có biết" in issue.message
    assert not report.ok


# ------------------------------------------------------------------ prompt


def test_prompt_lists_the_scene_plan_hooks_rules_and_banned_phrases() -> None:
    tpl = template(
        tone="vui",
        audience="sinh viên",
        sections=SECTIONS,
        hooks=['Tình huống: "Nếu mất ví…"'],
        ending="Kết bằng một câu hỏi.",
        rules=["Không bịa số liệu"],
        banned_phrases=["bạn có biết"],
        key_facts=True,
    )
    tpl["visuals"] = {"style": "anime", "rules": ["English only"]}
    _, user = llm_ollama.build_prompt(VideoRequest(idea="mèo", target_seconds=30), tpl)
    plan = script_check.scene_plan(tpl, 30)
    assert f"Viết đúng {plan.scenes} cảnh" in user and "đúng 2 câu" in user
    assert "Cảnh 1 — Mở đầu: câu hỏi" in user
    assert f"Cảnh {plan.scenes} — Kết" in user
    for text in ("sinh viên", "Nếu mất ví", "Kết bằng một câu hỏi.", "Không bịa số liệu"):
        assert text in user
    assert '"bạn có biết"' in user and "key_facts" in user and "English only" in user


def test_prompt_for_an_old_template_keeps_the_structure_list() -> None:
    tpl = {"scene_count": [3, 4], "script": {"structure": ["hook: gây tò mò"]}}
    _, user = llm_ollama.build_prompt(VideoRequest(idea="mèo", target_seconds=20), tpl)
    assert "3-4 cảnh" in user and "hook: gây tò mò" in user
    assert "key_facts" not in user and "Kế hoạch cảnh" not in user


def test_schema_asks_for_key_facts_first_only_when_the_template_wants_them() -> None:
    assert llm_ollama.script_schema({}) is llm_ollama.SCRIPT_SCHEMA
    schema = llm_ollama.script_schema({"script": {"key_facts": True}})
    assert list(schema["properties"]) == ["title", "key_facts", "scenes"]
    assert "key_facts" in schema["required"]
    # key_facts in the model output are ignored when the script is read
    script = llm_ollama.parse_script(
        '{"title": "t", "key_facts": ["a"], "scenes": [{"narration": "x", "visual_prompt": "y"}]}'
    )
    assert len(script.scenes) == 1


def test_schema_fixes_scene_and_sentence_count_from_the_plan() -> None:
    tpl = template(sections=SECTIONS)
    request = VideoRequest(idea="mèo", target_seconds=45)
    plan = script_check.scene_plan(tpl, 45)
    scenes = llm_ollama.script_schema(tpl, request)["properties"]["scenes"]
    assert scenes["minItems"] == scenes["maxItems"] == plan.scenes
    sentences = scenes["items"]["properties"]["sentences"]
    assert sentences["minItems"] == sentences["maxItems"] == 2
    assert "minLength" not in sentences["items"]  # forced lengths cut words (see docstring)
    # without a request (or without sections) the shape is free, as before
    assert "minItems" not in llm_ollama.script_schema(tpl)["properties"]["scenes"]


def test_parse_joins_sentences_and_strips_scene_labels() -> None:
    raw = json.dumps(
        {
            "title": "t",
            "scenes": [
                {
                    "sentences": ["Cảnh 1: Rau héo nhanh.", "Cảnh 2: Hãy lau khô."],
                    "visual_prompt": "v",
                },
                {"narration": "Scene 3 - Xong rồi.", "visual_prompt": "w"},
            ],
        },
        ensure_ascii=False,
    )
    script = llm_ollama.parse_script(raw)
    assert script.scenes[0].narration == "Rau héo nhanh. Hãy lau khô."
    no_stop = json.dumps(
        {"title": "t", "scenes": [{"sentences": ["Rau héo", "Lau khô!"], "visual_prompt": "v"}]},
        ensure_ascii=False,
    )
    assert llm_ollama.parse_script(no_stop).scenes[0].narration == "Rau héo. Lau khô!"
    assert script.scenes[1].narration == "Xong rồi."
    # the word "cảnh" inside a sentence is kept
    keep = json.dumps(
        {"title": "t", "scenes": [{"narration": "Cảnh đẹp nhất lúc 5 giờ.", "visual_prompt": "v"}]},
        ensure_ascii=False,
    )
    assert llm_ollama.parse_script(keep).scenes[0].narration == "Cảnh đẹp nhất lúc 5 giờ."


def test_revise_shows_the_previous_script_as_sentences() -> None:
    script = Script(title="t", scenes=[Scene(1, "Câu một. Câu hai!", "v")])
    payload = llm_ollama.script_payload(script, sentences=True)
    assert payload["scenes"][0]["sentences"] == ["Câu một.", "Câu hai!"]
    assert llm_ollama.script_payload(script, sentences=False)["scenes"][0]["narration"]


def test_repeated_sentences_block_only_when_the_template_forbids_them() -> None:
    script = Script(
        title="t",
        scenes=[
            Scene(1, "Rửa rau bằng nước lạnh rồi để ráo.", "v"),
            Scene(2, "Rửa rau bằng nước lạnh rồi để ráo!", "v"),
            Scene(3, "Vậy thôi. Vậy thôi.", "v"),
        ],
    )
    request = VideoRequest(idea="x", target_seconds=5)
    strict = {"scene_count": [1, 5], "script": {"forbid_repeats": True}}
    repeated = [
        i
        for i in script_check.check_script(script, request, strict).issues
        if i.code == "repeated_sentence"
    ]
    assert len(repeated) == 1 and repeated[0].scene == 2 and repeated[0].blocking
    loose = {"scene_count": [1, 5], "script": {}}
    codes = [i.code for i in script_check.check_script(script, request, loose).issues]
    assert "repeated_sentence" not in codes


def test_writer_sends_the_planned_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = []

    def fake_post(self, path, payload):
        sent.append(payload)
        return {
            "message": {
                "content": '{"title": "t", "key_facts": [], "scenes": '
                '[{"sentences": ["x"], "visual_prompt": "y"}]}'
            }
        }

    monkeypatch.setattr(llm_ollama.OllamaScriptWriter, "_post", fake_post)
    writer = llm_ollama.Qwen3_8B()
    tpl = template(key_facts=True, sections=SECTIONS)
    request = VideoRequest(idea="mèo", target_seconds=30)
    first = writer.write_script(request, tpl)
    writer.write_script(request, {})
    writer.revise_script(request, tpl, first, ["ngắn quá"])
    assert "key_facts" in sent[0]["format"]["properties"]
    assert "sentences" in sent[0]["format"]["properties"]["scenes"]["items"]["properties"]
    assert sent[1]["format"] is llm_ollama.SCRIPT_SCHEMA
    assert sent[2]["format"] == sent[0]["format"]
    previous = json.loads(sent[2]["messages"][2]["content"])
    assert previous["scenes"][0]["sentences"] == ["x."]


def test_shipped_templates_build_a_prompt_for_every_eval_length() -> None:
    ws = services.Workspace.open("ci", root=ROOT)
    for path in TEMPLATES:
        tpl = ws.template(path.stem)
        for seconds in (30, 45, 60):
            _, user = llm_ollama.build_prompt(
                VideoRequest(idea="ý tưởng", template=path.stem, target_seconds=seconds), tpl
            )
            assert "Kế hoạch cảnh" in user and "Cảnh 1 — " in user


# ------------------------------------------------------------------ image prompt


def test_image_prompt_drops_vietnamese_accents() -> None:
    assert visuals.ascii_fold("Bạch Đằng river, đồi thông") == "Bach Dang river, doi thong"
    assert visuals.ascii_fold("plain english") == "plain english"
    assert visuals.build_prompt("Phở bò in Hà Nội.", "cinematic") == "Pho bo in Ha Noi, cinematic"
