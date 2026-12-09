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


# --------------------------------------------------------------------------- S.7: telling order

TIMELINE = (
    "Nguồn: thử nghiệm.\n"
    "Năm 40, Trưng Trắc và Trưng Nhị khởi nghĩa ở Mê Linh. Nghĩa quân đánh chiếm Cổ Loa và Luy "
    "Lâu. Khởi nghĩa thắng lợi, Trưng Trắc được suy tôn làm vua. Năm 42, Mã Viện đem quân sang "
    "đàn áp. Hai Bà Trưng chiến đấu ở Lãng Bạc. Năm 43, Hai Bà Trưng hy sinh."
)


def test_out_of_order_finds_a_big_swap_only() -> None:
    told = [
        (1, "Năm 43, Hai Bà Trưng hy sinh."),  # the hook may start at the end
        (2, "Năm 40, Trưng Trắc và Trưng Nhị khởi nghĩa ở Mê Linh."),
        (3, "Năm 42, Mã Viện đem quân sang đàn áp."),
        (4, "Hai Bà Trưng chiến đấu ở Lãng Bạc."),
        (5, "Khởi nghĩa thắng lợi, Trưng Trắc được suy tôn làm vua."),
        (6, "Vì sao nghĩa quân đánh chiếm Cổ Loa và Luy Lâu?"),  # questions are not events
    ]
    assert grounding.out_of_order(told, TIMELINE) == [
        (
            "Khởi nghĩa thắng lợi, Trưng Trắc được suy tôn làm vua.",
            "Hai Bà Trưng chiến đấu ở Lãng Bạc.",
        )
    ]
    one_step = [
        (2, "Nghĩa quân đánh chiếm Cổ Loa và Luy Lâu."),
        (3, "Năm 40, Trưng Trắc và Trưng Nhị khởi nghĩa ở Mê Linh."),
    ]
    assert grounding.out_of_order(one_step, TIMELINE) == []
    msg = grounding.order_message(grounding.out_of_order(told, TIMELINE))
    assert "lại đứng sau" in msg and "đúng thứ tự trong nguồn" in msg


def test_check_script_reports_the_swap() -> None:
    from pathlib import Path

    from shortvid.core import config, script_check
    from shortvid.core.contracts import Scene, Script, VideoRequest

    root = Path(__file__).resolve().parents[2]
    tpl = config.load_template(root / "configs" / "templates" / "education.toml")
    swapped = Script(
        "t",
        [
            Scene(1, "Năm 40, Trưng Trắc và Trưng Nhị khởi nghĩa ở Mê Linh.", "v"),
            Scene(2, "Năm 43, Hai Bà Trưng hy sinh.", "v"),
            Scene(3, "Khởi nghĩa thắng lợi, Trưng Trắc được suy tôn làm vua.", "v"),
        ],
    )
    request = VideoRequest(idea="Hai Bà Trưng", language="vi", target_seconds=10, source=TIMELINE)
    codes = {i.code: i.blocking for i in script_check.check_script(swapped, request, tpl).issues}
    assert codes.get("out_of_order") is True


def test_a_wrong_fact_is_worse_than_a_wrong_order() -> None:
    from shortvid import services
    from shortvid.core.script_check import CheckReport, Issue

    fact = CheckReport(
        issues=[Issue("unsupported_sentence", "x")], estimated_seconds=20, target_seconds=20
    )
    order = CheckReport(
        issues=[Issue("out_of_order", "x"), Issue("too_short", "x")],
        estimated_seconds=10,
        target_seconds=20,
    )
    assert services._better(order, fact) and not services._better(fact, order)


WIN = "Khởi nghĩa thắng lợi, Trưng Trắc được suy tôn làm vua."


def test_misplaced_sentence_is_moved_back_into_place() -> None:
    from shortvid import services
    from shortvid.core.contracts import Scene, Script, VideoRequest

    told = Script(
        "t",
        [
            Scene(1, "Hai Bà Trưng là ai?", "v"),
            Scene(2, "Năm 40, Trưng Trắc và Trưng Nhị khởi nghĩa ở Mê Linh.", "v"),
            Scene(3, "Năm 42, Mã Viện đem quân sang đàn áp.", "v"),
            Scene(4, f"Năm 43, Hai Bà Trưng hy sinh. {WIN}", "v"),
        ],
    )
    request = VideoRequest(idea="x", language="vi", target_seconds=10, source=TIMELINE)
    fixed, moved = services.fix_order(told, request)
    assert moved == ["Khởi nghĩa thắng lợi, Trưng Trắc được suy tôn làm vua."]
    assert [s.narration for s in fixed.scenes] == [
        "Hai Bà Trưng là ai?",
        f"Năm 40, Trưng Trắc và Trưng Nhị khởi nghĩa ở Mê Linh. {WIN}",
        "Năm 42, Mã Viện đem quân sang đàn áp.",
        "Năm 43, Hai Bà Trưng hy sinh.",
    ]
    assert services.fix_order(fixed, request) is None


def test_a_sentence_matching_two_source_sentences_equally_is_not_placed() -> None:
    src = [grounding._bigrams(grounding._syllables(x)) for x in ["a b c d", "c d a b"]]
    assert grounding.source_position("a b c d", src) == 0  # covers all of the first
    tied = [grounding._bigrams(grounding._syllables(x)) for x in ["a b x", "a b y"]]
    assert grounding.source_position("a b", tied) is None


def test_move_sentences_skips_missing_targets() -> None:
    from shortvid.core import script_check
    from shortvid.core.contracts import Scene, Script

    s = Script("t", [Scene(1, "Một hai ba.", "v"), Scene(2, "Bốn năm sáu.", "v")])
    assert script_check.move_sentences(s, [((2, "Bốn năm sáu."), (9, "không có"), None)]) == s
    moved = script_check.move_sentences(s, [((2, "Bốn năm sáu."), None, (1, "Một hai ba."))])
    assert [x.narration for x in moved.scenes] == ["Bốn năm sáu. Một hai ba."]
