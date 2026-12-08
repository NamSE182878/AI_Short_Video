"""Usage-rights label of a finished video (SPEC §4, roadmap 1.11).

Every component used to make a video gets a label from its registry entry; the lowest label
wins. Pure logic: the caller says which components were used and passes the registry.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from shortvid.core.licensing import Commercial, LicenseEntry

SCHEMA_VERSION = 1


class Label(StrEnum):
    COMMERCIAL = "commercial"  # 🟢
    PERSONAL = "personal"  # 🟡
    TEST = "test"  # 🔴


RANK = {Label.TEST: 0, Label.PERSONAL: 1, Label.COMMERCIAL: 2}

LABEL_INFO: dict[Label, dict[str, str]] = {
    Label.COMMERCIAL: {
        "emoji": "🟢",
        "title": "Thương mại",
        "allowed": "Được kiếm tiền, quảng cáo, bán hàng, làm cho khách hàng, "
        "đăng kênh bật kiếm tiền.",
    },
    Label.PERSONAL: {
        "emoji": "🟡",
        "title": "Cá nhân / phi thương mại",
        "allowed": "Chỉ đăng để giải trí, chia sẻ cá nhân. Không bật kiếm tiền, "
        "không quảng cáo/bán hàng, không làm cho khách.",
    },
    Label.TEST: {
        "emoji": "🔴",
        "title": "Chỉ thử nghiệm",
        "allowed": "Chỉ xem riêng trên máy. Không đăng công khai.",
    },
}

# What each component did for the video, in plain Vietnamese.
ROLE_NAMES = {
    "script": "Viết kịch bản",
    "voice": "Giọng đọc",
    "subtitles": "Thời gian phụ đề",
    "images": "Ảnh",
    "music": "Nhạc nền",
    "font": "Font phụ đề",
    "composer": "Ghép video",
    "runtime": "Phần mềm chạy kèm",
}

# Software that runs on the user's machine. Its licence (e.g. GPL) governs copying and
# distributing the software, not the videos it makes, so its conditions do not bind the video.
SOFTWARE_ROLES = frozenset({"composer", "runtime"})

MONETISATION_WARNING = (
    "Kênh có bật kiếm tiền (YouTube Partner, TikTok Creator Rewards…) hoặc gắn sản phẩm/affiliate "
    "được tính là THƯƠNG MẠI, kể cả khi là kênh cá nhân."
)
AI_DISCLOSURE = (
    'Video này do AI tạo: hãy bật nhãn "nội dung do AI tạo" khi đăng (TikTok, YouTube, '
    "Facebook/Instagram đều yêu cầu)."
)
DISCLAIMER = "Nhãn là công cụ hỗ trợ, không phải tư vấn pháp lý."


@dataclass(frozen=True)
class UsedComponent:
    role: str  # key of ROLE_NAMES
    component_id: str
    detail: str = ""  # e.g. "cảnh 1, 3" when only some scenes used it


def component_label(entry: LicenseEntry | None, software: bool = False) -> tuple[Label, str]:
    """Label of one component and the reason in Vietnamese. `software`: a tool that runs on the
    user's machine (SOFTWARE_ROLES), whose licence conditions do not carry over to the video."""
    if entry is None:
        return Label.TEST, "chưa có trong sổ giấy phép — chưa biết có được dùng hay không"
    if entry.test_only:
        return Label.TEST, "chỉ dùng để kiểm thử, không phải nội dung để đăng"
    if entry.commercial is Commercial.UNKNOWN:
        return Label.TEST, "chưa rõ giấy phép có cho dùng thương mại không"
    if entry.commercial is Commercial.NO:
        return Label.PERSONAL, f"giấy phép {entry.license} không cho dùng thương mại"
    if entry.commercial is Commercial.CONDITIONAL and software:
        return Label.COMMERCIAL, (
            f"phần mềm chạy trên máy bạn — giấy phép {entry.license} chỉ ràng buộc việc phân phối "
            "phần mềm, không ràng buộc video làm ra"
        )
    if entry.commercial is Commercial.CONDITIONAL:
        return Label.COMMERCIAL, f"giấy phép {entry.license} cho dùng thương mại có điều kiện"
    return Label.COMMERCIAL, f"giấy phép {entry.license} cho dùng thương mại"


def video_rights(used: Iterable[UsedComponent], entries: dict[str, LicenseEntry]) -> dict[str, Any]:
    """The per-video label: lowest label of all components, with reasons and obligations."""
    components: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in used:
        key = (item.role, item.component_id)
        if key in seen:
            continue
        seen.add(key)
        entry = entries.get(item.component_id)
        software = item.role in SOFTWARE_ROLES
        label, reason = component_label(entry, software)
        components.append(
            {
                "role": item.role,
                "role_name": ROLE_NAMES.get(item.role, item.role),
                "id": item.component_id,
                "detail": item.detail,
                "name": entry.name if entry else item.component_id,
                "license": entry.license if entry else "",
                "commercial": str(entry.commercial) if entry else "unknown",
                "verified": bool(entry and entry.verified),
                "conditional": bool(entry and entry.commercial is Commercial.CONDITIONAL),
                "software": software,
                "attribution": bool(entry and entry.attribution),
                "credit": entry.credit if entry else "",
                "source": entry.source if entry else "",
                "label": str(label),
                "reason": reason,
                "user_note": entry.user_note if entry else "",
            }
        )
    if not components:
        raise ValueError("no components: cannot label a video made of nothing")

    overall = min((Label(c["label"]) for c in components), key=RANK.__getitem__)
    limiting = (
        [c for c in components if c["label"] == overall] if overall != Label.COMMERCIAL else []
    )
    # conditions that bind the video itself (content components, not software tools)
    conditional = [c for c in components if c["conditional"] and not c["software"]]
    warnings = [
        f"{c['name']}: điều kiện của giấy phép chưa được xác minh tại nguồn chính thức"
        for c in conditional
        if not c["verified"]
    ]
    info = LABEL_INFO[overall]
    reasons = [f"{c['role_name']} — {c['name']}: {c['reason']}" for c in limiting]
    if overall == Label.COMMERCIAL and conditional:
        reasons = [
            f"{c['role_name']} — {c['name']}: {c['user_note'] or c['reason']}" for c in conditional
        ]
    return {
        "schema": SCHEMA_VERSION,
        "label": str(overall),
        "emoji": info["emoji"],
        "title": info["title"]
        + (" (có điều kiện)" if overall == Label.COMMERCIAL and conditional else ""),
        "allowed": info["allowed"],
        "conditional": overall == Label.COMMERCIAL and bool(conditional),
        "reasons": reasons,
        "limiting": [c["id"] for c in limiting],
        "attribution": [
            c["credit"]
            or f"{c['name']} ({c['license']})" + (f" — {c['source']}" if c["source"] else "")
            for c in components
            if c["attribution"]
        ],
        "warnings": warnings,
        "monetisation_warning": MONETISATION_WARNING,
        "ai_disclosure": AI_DISCLOSURE,
        "disclaimer": DISCLAIMER,
        "components": components,
    }
