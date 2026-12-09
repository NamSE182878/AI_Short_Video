"""Roadmap S.6: with a source, the video is only as long as the source can fill."""

from __future__ import annotations

from shortvid.core import grounding

SOURCE = (
    "Nguồn: tóm tắt theo sách giáo khoa Lịch sử lớp 6 (dùng để thử nghiệm).\n"
    + "Năm 938, Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng. " * 10
)


def test_source_words_skip_the_line_naming_the_source() -> None:
    assert grounding.source_words(SOURCE) == 130
    one_line = "Theo báo Nhân Dân: Năm 938 có trận Bạch Đằng."
    assert grounding.source_words(one_line) == 10  # a single line is the source itself: kept


def test_fitted_seconds_lowers_but_never_raises_the_length() -> None:
    assert grounding.source_seconds(SOURCE, 3.8) == 27  # 130 × 0.8 ÷ 3.8
    assert grounding.fitted_seconds(60, SOURCE, 3.8) == 27
    assert grounding.fitted_seconds(20, SOURCE, 3.8) == 20  # already fits
    tiny = "Năm 938, Ngô Quyền đánh tan quân Nam Hán. " * 2
    assert grounding.fitted_seconds(60, tiny, 3.8) == grounding.DEFAULT_MIN_SECONDS
    cfg = {"retell_ratio": 0.4, "min_seconds": 10}
    assert grounding.fitted_seconds(60, SOURCE, 3.8, cfg) == 13


def test_note_says_why_and_what_to_do() -> None:
    note = grounding.short_source_note(60, 29)
    assert "29 giây" in note and "60 giây" in note and "nguồn dài hơn" in note


STORY = (
    "Nguồn: thử nghiệm.\n"
    "Năm 938, quân Nam Hán kéo vào xâm lược nước ta. Ngô Quyền cho đóng cọc gỗ xuống lòng sông "
    "Bạch Đằng. Lưu Hoằng Tháo tử trận. Năm 939, Ngô Quyền xưng vương, đóng đô ở Cổ Loa."
)


def test_source_sentences_drop_the_label_line() -> None:
    assert grounding.source_sentences(STORY) == [
        "Năm 938, quân Nam Hán kéo vào xâm lược nước ta",
        "Ngô Quyền cho đóng cọc gỗ xuống lòng sông Bạch Đằng",
        "Lưu Hoằng Tháo tử trận",
        "Năm 939, Ngô Quyền xưng vương, đóng đô ở Cổ Loa",
    ]


def test_uncovered_ideas_finds_what_the_script_left_out() -> None:
    script = "Năm 938 quân Nam Hán xâm lược nước ta. Ngô Quyền đóng cọc gỗ xuống sông Bạch Đằng."
    assert grounding.uncovered_ideas(script, STORY) == [
        "Lưu Hoằng Tháo tử trận",
        "Năm 939, Ngô Quyền xưng vương, đóng đô ở Cổ Loa",
    ]
    msg = grounding.coverage_message(grounding.uncovered_ideas(script, STORY))
    assert "“Lưu Hoằng Tháo tử trận”" in msg and "đúng thứ tự" in msg


def test_short_script_with_ideas_left_must_add_them() -> None:
    from pathlib import Path

    from shortvid.core import config, script_check
    from shortvid.core.contracts import Scene, Script, VideoRequest

    root = Path(__file__).resolve().parents[2]
    tpl = config.load_template(root / "configs" / "templates" / "education.toml")
    short = Script("t", [Scene(1, "Năm 938, quân Nam Hán kéo vào xâm lược nước ta.", "v")])
    request = VideoRequest(idea="Bạch Đằng", language="vi", target_seconds=20, source=STORY)
    issue = next(
        i
        for i in script_check.check_script(short, request, tpl).issues
        if i.code == "missing_ideas"
    )
    assert issue.blocking and "Cổ Loa" in issue.message
    plain = VideoRequest(idea="Bạch Đằng", language="vi", target_seconds=20)
    codes = [i.code for i in script_check.check_script(short, plain, tpl).issues]
    assert "missing_ideas" not in codes
