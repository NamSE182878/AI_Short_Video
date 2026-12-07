---
name: vet-repo
description: Vet a GitHub repository (and its Hugging Face model weights) BEFORE cloning, installing or using it — malware/supply-chain red flags, license and commercial-use rights, dependency risks, maintenance health — and write a report. Use whenever the user mentions a repo or model to clone, pip install from git, try, or adopt (e.g. "clone X", "dùng repo Y", "kiểm tra repo này"), and always before any `git clone`, `pip install git+...`, or ComfyUI custom node install.
---

# Vet a repository before cloning

**Rule: nothing is cloned, installed or run until this skill has produced a report and the
user has approved.** That includes ComfyUI custom nodes and `pip install git+...`.

## 1. Identify what to check

- The GitHub repo URL. If the user gave a name only, find the **official** repo (author's
  page, paper, PyPI `project_urls`, Hugging Face model card link). Watch for look-alike
  forks and typosquats; note stars/owner of the one you chose.
- The **model weights** the repo uses (Hugging Face ids from its README/config). Code license
  and weights license are separate; both matter.
- Pinned commit or release tag the user would actually use.

## 2. Automated scan (no clone, no code execution)

From `backend/`:

```
uv run shortvid vet-repo <github-url> --hf <owner/model> [--hf ...] --out ../docs/legal/vetting/<owner>__<repo>.md
```

It checks: repo health (stars, age, archived, last push), license + commercial verdict,
non-commercial terms in LICENSE/MODEL_LICENSE/NOTICE files, prebuilt binaries, pickle files,
archives, submodules, suspicious code (exec of decoded data, curl|bash, encoded PowerShell,
exfiltration webhooks, credential-store access, obfuscation, long base64 blobs, setup.py
side effects, npm install hooks, unsafe `torch.load`, `trust_remote_code`), dependencies vs
OSV (incl. `MAL-` malicious package entries), and HF model license/gating/pickle files.
Exit code 1 = security verdict BLOCK.

If GitHub rate-limits (60 req/h unauthenticated), ask the user to set `GITHUB_TOKEN`
(a read-only fine-grained token) in their own shell — never ask them to paste it in chat.

## 3. Manual review (required — the scanner only finds candidates)

1. **Every HIGH and MEDIUM finding**: open the file at the line (GitHub web or
   `raw.githubusercontent.com`) and decide: real threat, or benign (e.g. base64 test fixture,
   legit compiled extension). Record the decision in the report under "Review notes".
2. **Install path**: read README install steps, `setup.py`/`pyproject.toml`, install
   scripts and Dockerfile. Anything downloaded at install/run time (weights, binaries,
   other repos) is part of the supply chain — list the URLs and vet them.
3. **License, fully**: read LICENSE and any MODEL_LICENSE / weights license / model card.
   Check: commercial use, revenue thresholds, attribution, territory limits, use-based
   restrictions, copyleft (GPL/AGPL) and how we would use it (separate process vs import vs
   bundle), training-data licenses passed through (e.g. CC-BY-NC datasets), and any
   dependency with a stricter license (e.g. espeak-ng GPL used for phonemes).
4. **Dependencies**: scan the scanner's dependency list for typosquats (names one letter off
   popular packages) and anything pinned to a git URL.
5. **Releases**: prefer a tagged release; note if releases ship binaries not built from source.
6. Optional, with the user's consent: submit release binaries' SHA-256 to VirusTotal
   (lookup by hash only, never upload private files).

## 4. Decide and record

Append to the report:

```
## Review notes (<date>)
- Security: OK / REVIEW / BLOCK — <why>
- License: <code license> / <weights license> — commercial: yes|conditional|no|unknown — <conditions>
- How we may use it: import as library | separate process/service | dev-only | do not use
- Pin: <tag or commit SHA>
```

Then:
- Add/update entries in `registry/licenses.toml` (runtime + weights, separately), linking the
  report in `notes`. Use `verified = true` only for licenses actually read in full.
- Tell the user in Vietnamese: verdict, commercial status, conditions, and the
  recommendation. **Ask before cloning.**

## 5. If approved: clone safely

- Clone into `third_party/<repo>` (git-ignored) at the pinned tag/commit:
  `git clone --depth 1 --branch <tag> <url> third_party/<repo>` (or fetch the commit).
  Never `--recurse-submodules` before the submodules are vetted.
- Prefer installing the released package from PyPI at a pinned version over cloning, when
  one exists — then run `uv add`, and `uv.lock` records hashes.
- Do not run install scripts or notebooks before the manual review above; run new code in a
  separate venv first.
- Re-vet when bumping to a new tag.
