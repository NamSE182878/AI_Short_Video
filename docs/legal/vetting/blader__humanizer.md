# Vetting report: blader/humanizer

- Checked: 2026-12-08T20:18:03 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **MIT** · commercial: **yes** · permissive
- Stars 78368 · forks 6190 · open issues 21 · owner User
- Created 2026-01-18 · last push 2026-11-19 · archived False · fork False
- Files scanned 2 · skipped 0 · dependencies 0
- License-like files: LICENSE

## Findings

None.

## Review notes (2026-12-09)

- Security: **OK**. Read every file in full, without cloning or running anything: `SKILL.md`, `AGENTS.md`, `README.md`, `LICENSE`, `package.json`, plugin manifests, `agents/openai.yaml`, `.github/workflows/validate.yml`, `scripts/validate-package.py`.
  - The repo is Markdown plus one validator script. The script uses stdlib only, reads local files and makes no network calls.
  - No hooks, no MCP servers, no binaries, no install scripts.
  - `SKILL.md` contains no hidden instructions. It explicitly tells the agent to treat input text as data, not instructions.
  - The README links to a sponsor (cfo.ai, with utm parameters). This is advertising, not a risk.
- License: MIT (Siqi Chen, 2025). Commercial use: yes. The pattern list comes from Wikipedia "Signs of AI writing" (CC BY-SA). We only adapt ideas, and copy no text.
- How we may use it:
  - **Dev-only**, as a Claude Code skill to edit docs if wanted. It does not go into the product.
  - **Ideas only for the product**: the skill is written for English. Some patterns ("không phải X mà là Y", empty closing sentences, forced triads, sales language, inflated significance) carry over to Vietnamese and can go into our own `banned_phrases`/`rules` in templates or into `script_check`, written in Vietnamese ourselves.
  - Do not ship `SKILL.md` as a prompt for the local LLM: it is 5,000 English words and too long for qwen3:8b.
- Pin: tag `v4.0.0` = commit `a32f24407364c74c812b43c15926d638bee1e072`.
