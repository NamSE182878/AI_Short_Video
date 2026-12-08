"""Pre-clone vetting of a GitHub repository and optional Hugging Face models.

Reads metadata and source text over HTTPS only: nothing is cloned, installed or executed.
Checks: repository health, license (commercial use), suspicious code patterns, prebuilt
binaries and pickle files, submodules, and dependencies against OSV (incl. malicious packages).

This is automated risk screening. It cannot prove a repository is safe; HIGH/MEDIUM findings
need a human (or Claude) to read the flagged lines. See the /vet-repo skill.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Any

GITHUB_API = "https://api.github.com"
RAW_HOST = "https://raw.githubusercontent.com"
HF_API = "https://huggingface.co/api/models"
OSV_BATCH = "https://api.osv.dev/v1/querybatch"
USER_AGENT = "shortvid-vet-repo/1"
MAX_FILE_BYTES = 300_000
MAX_HITS_PER_RULE_PER_FILE = 3


class Severity(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


SEVERITY_ORDER = [Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO]


@dataclass(frozen=True)
class Finding:
    severity: Severity
    rule: str
    message: str
    path: str = ""
    line: int = 0
    snippet: str = ""


@dataclass
class LicenseVerdict:
    spdx: str
    commercial: str  # yes | conditional | no | unknown
    reason: str


@dataclass
class HfReport:
    model_id: str
    license: LicenseVerdict
    gated: bool
    pickle_files: list[str]
    safetensors_files: int
    downloads: int
    last_modified: str


@dataclass
class Report:
    target: str
    checked_at: str
    metadata: dict[str, Any] = field(default_factory=dict)
    license: LicenseVerdict | None = None
    other_license_files: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    dependencies: list[tuple[str, str, str | None]] = field(default_factory=list)
    scanned_files: int = 0
    skipped_files: int = 0
    hf: list[HfReport] = field(default_factory=list)

    @property
    def security_verdict(self) -> str:
        sev = {f.severity for f in self.findings}
        if Severity.HIGH in sev:
            return "BLOCK"
        if Severity.MEDIUM in sev:
            return "REVIEW"
        return "OK"


# --------------------------------------------------------------------------- licenses

PERMISSIVE = {
    s.lower()
    for s in (
        "MIT", "MIT-0", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Unlicense",
        "0BSD", "Zlib", "BSL-1.0", "CC0-1.0", "PSF-2.0", "Python-2.0", "CC-BY-4.0",
    )
}  # fmt: skip
NC_TEXT = re.compile(
    r"non[- ]?commercial (use|purposes?|licen[cs]e)|for (non-?profit|research|academic)"
    r"( purposes)? only|not (be )?(used )?for (any )?commercial|CC[- ]BY[- ]NC",
    re.IGNORECASE,
)


def classify_license(spdx: str | None, text: str = "") -> LicenseVerdict:
    """Map an SPDX id (GitHub) or license tag (Hugging Face) to a commercial-use verdict."""
    s = (spdx or "").strip()
    low = s.lower()
    if text and NC_TEXT.search(text):
        return LicenseVerdict(s or "?", "no", "license text has non-commercial/research-only terms")
    if not s or low in {"noassertion", "other", "unknown"}:
        return LicenseVerdict(s or "none", "unknown", "no standard license; read the file manually")
    if low in PERMISSIVE or low in {"bsd", "apache license 2.0"}:
        return LicenseVerdict(s, "yes", "permissive")
    if "-nc" in low or "noncommercial" in low:
        return LicenseVerdict(s, "no", "non-commercial license")
    if low.startswith("agpl"):
        return LicenseVerdict(
            s, "conditional", "AGPL: network use triggers source disclosure; do not link/bundle"
        )
    if low.startswith("gpl"):
        return LicenseVerdict(
            s, "conditional", "GPL: run as a separate process; distributing it needs a source offer"
        )
    if low.startswith(("lgpl", "mpl", "epl")):
        return LicenseVerdict(s, "conditional", "weak copyleft: changes to the library stay open")
    if "rail" in low:
        return LicenseVerdict(s, "conditional", "RAIL: use-based restrictions to pass on to users")
    return LicenseVerdict(s, "unknown", "license not in the known list; read it")


# --------------------------------------------------------------------------- code scan

_RULES: list[tuple[str, Severity, str, str]] = [
    (
        "exec-decoded",
        Severity.HIGH,
        r"\b(exec|eval)\s*\(\s*(base64|codecs|zlib|marshal|bytes\.fromhex|"
        r"__import__\(\s*['\"](base64|zlib|marshal))",
        "exec/eval of decoded or compressed data",
    ),
    (
        "download-exec",
        Severity.HIGH,
        r"(curl|wget|Invoke-WebRequest|iwr|irm|Invoke-RestMethod)\b[^\n]*\|\s*"
        r"(sh|bash|iex|python3?|Invoke-Expression)\b",
        "download piped straight into an interpreter",
    ),
    (
        "ps-encoded",
        Severity.HIGH,
        r"(?i)powershell[^\n]*\s-(e|ec|enc|encodedcommand)\s+[A-Za-z0-9+/=]{40,}",
        "encoded PowerShell command",
    ),
    (
        "exfil-endpoint",
        Severity.HIGH,
        r"(?i)(discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|pastebin\.com/raw|"
        r"transfer\.sh|webhook\.site|requestbin|ngrok(-free)?\.(io|app))",
        "known data-exfiltration endpoint",
    ),
    (
        "credential-store",
        Severity.HIGH,
        r"(?i)(Login Data\b|wallet\.dat|\.ssh[/\\]+id_(rsa|ed25519)|Local Storage[/\\]+leveldb|"
        r"keychain-db|\\Network\\Cookies)",
        "touches browser/wallet/SSH credential stores",
    ),
    ("marshal-loads", Severity.MEDIUM, r"\bmarshal\.loads\s*\(", "loads marshalled bytecode"),
    (
        "obfuscator",
        Severity.MEDIUM,
        r"(?i)\b(pyarmor|__pyarmor__|pyobfuscate|javascript-obfuscator)\b",
        "code obfuscation tool",
    ),
    ("long-base64", Severity.MEDIUM, r"[A-Za-z0-9+/]{500,}={0,2}", "very long base64-like blob"),
    ("hex-escapes", Severity.MEDIUM, r"(\\x[0-9a-fA-F]{2}){60,}", "long hex-escaped string"),
    (
        "unsafe-pickle",
        Severity.LOW,
        r"\b(pickle|cPickle|dill|joblib)\.loads?\s*\(|"
        r"torch\.load\s*\((?![^)]*weights_only\s*=\s*True)",
        "loads pickle data (runs code if the file is untrusted)",
    ),
    (
        "trust-remote-code",
        Severity.LOW,
        r"trust_remote_code\s*=\s*True",
        "executes code shipped inside a model repo",
    ),
]
RULES = [(rid, sev, re.compile(rx), msg) for rid, sev, rx, msg in _RULES]

SETUP_NETWORK = re.compile(r"\b(urllib|requests|http\.client|socket|subprocess|os\.system)\b")
NPM_HOOK = re.compile(r"\"(pre|post)?install\"\s*:")
# Official vendor installers commonly piped to a shell. Still worth noting, not a malware sign.
TRUSTED_INSTALLERS = re.compile(
    r"https://(astral\.sh/uv/|get\.docker\.com|sh\.rustup\.rs|ollama\.com/install|"
    r"bun\.sh/install|deno\.land/install|raw\.githubusercontent\.com/nvm-sh/nvm/)"
)
PICKLE_GROUP_THRESHOLD = 5


COMMENT_PREFIXES = ("#", "//", "*", "/*", "<!--", "--", "REM ", "rem ", "::")


def _in_comment(text: str, pos: int) -> bool:
    """True if the match sits on a line that is a comment (code there cannot execute)."""
    line_start = text.rfind("\n", 0, pos) + 1
    stripped = text[line_start:pos].lstrip()
    return stripped.startswith(COMMENT_PREFIXES)


def scan_text(path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    lines = text.splitlines()

    def add(sev: Severity, rule: str, msg: str, pos: int) -> None:
        line_no = text.count("\n", 0, pos) + 1
        snippet = lines[line_no - 1].strip()[:160] if line_no <= len(lines) else ""
        findings.append(Finding(sev, rule, msg, path, line_no, snippet))

    for rule, sev, rx, msg in RULES:
        for i, m in enumerate(rx.finditer(text)):
            if i >= MAX_HITS_PER_RULE_PER_FILE:
                break
            if sev is Severity.HIGH and _in_comment(text, m.start()):
                add(Severity.LOW, f"{rule}-in-comment", f"{msg} (comment only)", m.start())
                continue
            if rule == "download-exec" and TRUSTED_INSTALLERS.search(m.group(0)):
                add(Severity.LOW, "official-installer", "official installer piped to a shell",
                    m.start())  # fmt: skip
                continue
            add(sev, rule, msg, m.start())

    name = PurePosixPath(path).name
    if name == "setup.py":
        m = SETUP_NETWORK.search(text)
        if m:
            add(
                Severity.MEDIUM, "setup-side-effects", "setup.py uses network/subprocess", m.start()
            )
    if name == "package.json":
        m = NPM_HOOK.search(text)
        if m:
            add(Severity.MEDIUM, "npm-install-hook", "npm install hook runs code", m.start())
    return findings


# --------------------------------------------------------------------------- tree rules

EXECUTABLE_EXT = {
    ".exe", ".dll", ".scr", ".msi", ".com", ".pif", ".cpl", ".sys", ".jar", ".apk",
    ".dmg", ".pkg", ".so", ".dylib", ".pyd",
}  # fmt: skip
PICKLE_EXT = {".pt", ".pth", ".ckpt", ".pkl", ".pickle", ".joblib", ".bin"}
ARCHIVE_EXT = {".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".xz"}
SCRIPT_EXT = {".sh", ".bash", ".bat", ".cmd", ".ps1", ".psm1", ".vbs"}
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts"} | SCRIPT_EXT
MANIFESTS = {"setup.py", "setup.cfg", "pyproject.toml", "package.json", "Dockerfile", "Makefile"}
SKIP_PARTS = {"node_modules", "dist", "build", "vendor", "third_party", "site-packages"}
LICENSE_NAME = re.compile(r"(?i)^(model[_-]?)?(licen[cs]e|copying|notice)(\.[a-z]+)?$")


def _is_requirements(name: str) -> bool:
    return name.startswith("requirements") and name.endswith(".txt")


def select_files(tree: list[dict], max_files: int) -> tuple[list[str], int]:
    """Pick text files to scan: manifests and scripts first, then code by depth."""
    picked: list[tuple[int, int, str]] = []
    skipped = 0
    for item in tree:
        if item.get("type") != "blob":
            continue
        path = item["path"]
        p = PurePosixPath(path)
        if SKIP_PARTS.intersection(p.parts) or p.name.endswith(".min.js"):
            continue
        is_manifest = p.name in MANIFESTS or _is_requirements(p.name)
        if not is_manifest and p.suffix.lower() not in CODE_EXT:
            continue
        if item.get("size", 0) > MAX_FILE_BYTES:
            skipped += 1
            continue
        priority = 0 if is_manifest or p.suffix.lower() in SCRIPT_EXT else 1
        picked.append((priority, len(p.parts), path))
    picked.sort()
    skipped += max(0, len(picked) - max_files)
    return [path for _, _, path in picked[:max_files]], skipped


def tree_findings(tree: list[dict]) -> list[Finding]:
    findings: list[Finding] = []
    pickles: list[str] = []
    for item in tree:
        if item.get("type") != "blob":
            continue
        path = item["path"]
        ext = PurePosixPath(path).suffix.lower()
        if ext in EXECUTABLE_EXT:
            findings.append(
                Finding(Severity.MEDIUM, "prebuilt-binary", "binary cannot be audited", path)
            )
        elif ext in PICKLE_EXT:
            pickles.append(path)
        elif ext in ARCHIVE_EXT:
            findings.append(Finding(Severity.LOW, "archive", "archive in repo; inspect", path))
    msg = "pickle-format file (prefer safetensors)"
    if len(pickles) > PICKLE_GROUP_THRESHOLD:
        msg = f"{len(pickles)} pickle-format files (prefer safetensors), e.g."
        findings.append(Finding(Severity.LOW, "pickle-file", msg, pickles[0]))
    else:
        findings += [Finding(Severity.LOW, "pickle-file", msg, p) for p in pickles]
    return findings


# --------------------------------------------------------------------------- dependencies

REQ_LINE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*(==\s*([^\s;,#]+))?")


def parse_requirement(spec: str) -> tuple[str, str | None] | None:
    spec = spec.split(" #")[0].strip()
    if not spec or spec.startswith(("#", "-")) or "://" in spec:
        return None
    m = REQ_LINE.match(spec)
    if not m:
        return None
    return m.group(1).lower().replace("_", "-"), m.group(4)


def parse_dependencies(path: str, text: str) -> tuple[list[tuple[str, str, str | None]], list]:
    """Return ([(ecosystem, name, pinned_version)], findings) for a manifest file."""
    deps: list[tuple[str, str, str | None]] = []
    findings: list[Finding] = []
    name = PurePosixPath(path).name
    specs: list[str] = []
    if _is_requirements(name):
        specs = text.splitlines()
    elif name == "pyproject.toml":
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            return deps, findings
        project = data.get("project", {})
        specs = list(project.get("dependencies", []))
        for group in project.get("optional-dependencies", {}).values():
            specs.extend(group)
    elif name == "package.json":
        try:
            pkg = json.loads(text)
        except json.JSONDecodeError:
            return deps, findings
        for section in ("dependencies", "devDependencies", "optionalDependencies"):
            for dep, ver in (pkg.get(section) or {}).items():
                exact = ver if re.fullmatch(r"\d+\.\d+\.\d+[\w.-]*", str(ver)) else None
                deps.append(("npm", dep, exact))
        return deps, findings
    for spec in specs:
        if re.search(r"(git\+|https?://)", spec):
            msg = "dependency bypasses the package index"
            findings.append(
                Finding(Severity.LOW, "direct-url-dep", msg, path, snippet=spec.strip()[:160])
            )
            continue
        parsed = parse_requirement(spec)
        if parsed:
            deps.append(("PyPI", *parsed))
    return deps, findings


# --------------------------------------------------------------------------- HTTP


def _github_token() -> str | None:
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        return tok
    gh = shutil.which("gh")
    if gh:
        try:
            out = subprocess.run([gh, "auth", "token"], capture_output=True, text=True, timeout=10)
            return out.stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            return None
    return None


class Http:
    def __init__(self, github_token: str | None = None) -> None:
        self.github_token = github_token

    def _open(self, url: str, data: bytes | None = None) -> bytes:
        headers = {"User-Agent": USER_AGENT}
        if url.startswith(GITHUB_API):
            headers["Accept"] = "application/vnd.github+json"
            if self.github_token:
                headers["Authorization"] = f"Bearer {self.github_token}"
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()

    def json(self, url: str, payload: Any = None) -> Any:
        data = json.dumps(payload).encode() if payload is not None else None
        return json.loads(self._open(url, data))

    def text(self, url: str) -> str:
        return self._open(url).decode("utf-8", errors="replace")


# --------------------------------------------------------------------------- main checks

REPO_URL = re.compile(r"github\.com[/:]([^/\s]+)/([^/\s#?]+?)(?:\.git)?/?$")


def parse_repo_url(url: str) -> tuple[str, str]:
    m = REPO_URL.search(url.strip())
    if not m:
        raise ValueError(f"not a GitHub repository URL: {url}")
    return m.group(1), m.group(2)


def _days_since(iso: str) -> int:
    return (datetime.now(UTC) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days


def _metadata_findings(meta: dict) -> list[Finding]:
    out: list[Finding] = []
    if meta.get("archived"):
        out.append(Finding(Severity.MEDIUM, "archived", "repository is archived (unmaintained)"))
    if meta.get("pushed_at") and _days_since(meta["pushed_at"]) > 365:
        out.append(Finding(Severity.LOW, "stale", "no push for over a year"))
    if meta.get("created_at") and _days_since(meta["created_at"]) < 30:
        out.append(Finding(Severity.LOW, "new-repo", "repository is less than 30 days old"))
    if meta.get("stargazers_count", 0) < 50:
        out.append(Finding(Severity.LOW, "low-adoption", "fewer than 50 stars"))
    if meta.get("fork"):
        out.append(Finding(Severity.INFO, "fork", "repository is a fork; vet the upstream too"))
    return out


def _osv_findings(http: Http, deps: list[tuple[str, str, str | None]]) -> list[Finding]:
    if not deps:
        return []
    queries = []
    for eco, name, ver in deps:
        q: dict[str, Any] = {"package": {"name": name, "ecosystem": eco}}
        if ver:
            q["version"] = ver
        queries.append(q)
    findings: list[Finding] = []
    for start in range(0, len(queries), 500):
        chunk = queries[start : start + 500]
        try:
            results = http.json(OSV_BATCH, {"queries": chunk}).get("results", [])
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            findings.append(Finding(Severity.INFO, "osv-unavailable", f"OSV query failed: {exc}"))
            return findings
        for (eco, name, ver), res in zip(deps[start : start + 500], results, strict=False):
            ids = [v["id"] for v in res.get("vulns", [])]
            mal = [i for i in ids if i.startswith("MAL-")]
            label = f"{eco}:{name}" + (f"=={ver}" if ver else "")
            if mal:
                sev = Severity.HIGH if ver else Severity.MEDIUM
                msg = "known MALICIOUS package/version" if ver else "package had malicious releases"
                detail = ", ".join(mal[:5])
                findings.append(Finding(sev, "osv-malicious", f"{label}: {msg}", snippet=detail))
            elif ver and ids:
                msg = f"{label}: {len(ids)} known vulns"
                detail = ", ".join(ids[:5])
                findings.append(Finding(Severity.LOW, "osv-vuln", msg, snippet=detail))
    return findings


def vet_hf_model(http: Http, model_id: str) -> HfReport:
    data = http.json(f"{HF_API}/{model_id}")
    card = data.get("cardData") or {}
    lic = card.get("license")
    if not lic:
        lic = next((t[8:] for t in data.get("tags", []) if t.startswith("license:")), None)
    files = [s["rfilename"] for s in data.get("siblings", [])]
    pickles = [f for f in files if PurePosixPath(f).suffix.lower() in PICKLE_EXT]
    verdict = classify_license(lic)
    if card.get("license_name"):
        verdict.reason += f" (license_name: {card['license_name']})"
    return HfReport(
        model_id=model_id,
        license=verdict,
        gated=bool(data.get("gated")),
        pickle_files=pickles,
        safetensors_files=sum(f.endswith(".safetensors") for f in files),
        downloads=int(data.get("downloads", 0)),
        last_modified=str(data.get("lastModified", "")),
    )


def vet_repo(url: str, hf_models: list[str] | None = None, max_files: int = 400) -> Report:
    owner, name = parse_repo_url(url)
    http = Http(_github_token())
    report = Report(target=f"{owner}/{name}", checked_at=datetime.now(UTC).isoformat()[:19])

    try:
        meta = http.json(f"{GITHUB_API}/repos/{owner}/{name}")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ValueError(f"{owner}/{name}: not found or private") from None
        if exc.code == 403:
            raise RuntimeError("GitHub API rate limit hit; set GITHUB_TOKEN") from None
        raise
    branch = meta["default_branch"]
    report.metadata = {
        k: meta.get(k)
        for k in (
            "full_name", "description", "stargazers_count", "forks_count", "open_issues_count",
            "archived", "fork", "created_at", "pushed_at", "default_branch",
        )
    }  # fmt: skip
    report.metadata["owner_type"] = (meta.get("owner") or {}).get("type")
    report.findings += _metadata_findings(meta)

    license_text = ""
    spdx = (meta.get("license") or {}).get("spdx_id")
    try:
        lic = http.json(f"{GITHUB_API}/repos/{owner}/{name}/license")
        license_text = base64.b64decode(lic.get("content", "")).decode("utf-8", "replace")
    except urllib.error.HTTPError:
        pass
    report.license = classify_license(spdx, license_text)

    tree_resp = http.json(f"{GITHUB_API}/repos/{owner}/{name}/git/trees/{branch}?recursive=1")
    tree = tree_resp.get("tree", [])
    if tree_resp.get("truncated"):
        report.findings.append(
            Finding(Severity.INFO, "tree-truncated", "file list truncated by GitHub; partial scan")
        )
    report.findings += tree_findings(tree)

    def raw(path: str) -> str:
        quoted = urllib.parse.quote(path)
        return http.text(f"{RAW_HOST}/{owner}/{name}/{branch}/{quoted}")

    paths = {item["path"] for item in tree if item.get("type") == "blob"}
    if ".gitmodules" in paths:
        for sub in re.findall(r"url\s*=\s*(\S+)", raw(".gitmodules")):
            report.findings.append(
                Finding(Severity.INFO, "submodule", f"submodule {sub}: vet it separately")
            )
    if ".gitattributes" in paths and "filter=lfs" in raw(".gitattributes"):
        report.findings.append(Finding(Severity.INFO, "git-lfs", "uses Git LFS for large files"))

    extra_licenses = [
        p for p in paths if LICENSE_NAME.match(PurePosixPath(p).name) and p.count("/") <= 1
    ]
    report.other_license_files = sorted(extra_licenses)
    for p in extra_licenses:
        if NC_TEXT.search(raw(p)):
            report.findings.append(
                Finding(Severity.MEDIUM, "nc-license-file", "non-commercial terms in file", p)
            )

    selected, report.skipped_files = select_files(tree, max_files)

    def fetch(path: str) -> tuple[str, str | None]:
        try:
            return path, raw(path)
        except (urllib.error.URLError, TimeoutError):
            return path, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        for path, text in pool.map(fetch, selected):
            if text is None:
                report.skipped_files += 1
                continue
            report.scanned_files += 1
            report.findings += scan_text(path, text)
            deps, dep_findings = parse_dependencies(path, text)
            report.dependencies += deps
            report.findings += dep_findings

    report.dependencies = sorted(set(report.dependencies), key=lambda d: (d[0], d[1], d[2] or ""))
    report.findings += _osv_findings(http, report.dependencies)
    for model_id in hf_models or []:
        try:
            report.hf.append(vet_hf_model(http, model_id))
        except urllib.error.HTTPError as exc:
            report.findings.append(
                Finding(Severity.MEDIUM, "hf-unavailable", f"HF model {model_id}: HTTP {exc.code}")
            )
    return report


# --------------------------------------------------------------------------- output


def render_markdown(r: Report) -> str:
    m = r.metadata
    out = [
        f"# Vetting report: {r.target}",
        "",
        f"- Checked: {r.checked_at} UTC (automated, pre-clone, no code executed)",
        f"- Security verdict: **{r.security_verdict}**",
    ]
    if r.license:
        out.append(
            f"- Repo license: **{r.license.spdx}** · commercial: **{r.license.commercial}** "
            f"· {r.license.reason}"
        )
    out += [
        f"- Stars {m.get('stargazers_count')} · forks {m.get('forks_count')} · "
        f"open issues {m.get('open_issues_count')} · owner {m.get('owner_type')}",
        f"- Created {str(m.get('created_at'))[:10]} · last push {str(m.get('pushed_at'))[:10]} "
        f"· archived {m.get('archived')} · fork {m.get('fork')}",
        f"- Files scanned {r.scanned_files} · skipped {r.skipped_files} · "
        f"dependencies {len(r.dependencies)}",
    ]
    if r.other_license_files:
        out.append(f"- License-like files: {', '.join(r.other_license_files)}")
    for hf in r.hf:
        out.append(
            f"- HF `{hf.model_id}`: license **{hf.license.spdx}** · commercial "
            f"**{hf.license.commercial}** ({hf.license.reason}) · gated {hf.gated} · "
            f"safetensors {hf.safetensors_files} · pickle {len(hf.pickle_files)} · "
            f"downloads {hf.downloads}"
        )
    out += ["", "## Findings", ""]
    if not r.findings:
        out.append("None.")
    for sev in SEVERITY_ORDER:
        group = [f for f in r.findings if f.severity is sev]
        if not group:
            continue
        out.append(f"### {sev.upper()} ({len(group)})")
        shown = group if sev in (Severity.HIGH, Severity.MEDIUM) else group[:25]
        for f in shown:
            loc = ""
            if f.path:
                loc = f" `{f.path}:{f.line}`" if f.line else f" `{f.path}`"
            snip = f" — `{f.snippet.replace('`', "'")}`" if f.snippet else ""
            out.append(f"- [{f.rule}]{loc} {f.message}{snip}")
        if len(shown) < len(group):
            out.append(f"- … {len(group) - len(shown)} more")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def to_json(r: Report) -> str:
    def default(o: Any) -> Any:
        if hasattr(o, "__dataclass_fields__"):
            return {k: getattr(o, k) for k in o.__dataclass_fields__}
        return str(o)

    payload = default(r)
    payload["security_verdict"] = r.security_verdict
    return json.dumps(payload, default=default, ensure_ascii=False, indent=2)
