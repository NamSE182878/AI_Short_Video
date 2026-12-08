# Vetting report: Vincentwei1021/video-shotcraft

- Checked: 2026-12-08T20:23:50 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **Apache-2.0** · commercial: **yes** · permissive
- Stars 25859 · forks 2328 · open issues 9 · owner User
- Created 2026-07-19 · last push 2026-12-05 · archived False · fork False
- Files scanned 74 · skipped 0 · dependencies 21
- License-like files: LICENSE

## Findings

### LOW (1)
- [osv-vuln] npm:zod==4.3.6: 1 known vulns — `GHSA-mrhx-c7xc-m3w5`

## Review notes (2026-12-09)

Manual review read, without cloning or running anything: README, SKILL.md, LICENSE, `package.json`, `template/package.json`, `assets/audio/ATTRIBUTION.md`, `assets/scripts/sfx-source.py`, and the full file tree (pin `4f563b9`).

- Security: **OK**.
  - No install hooks, no binaries other than media (mp3/png/webp), no hidden instructions found in SKILL.md.
  - `sfx-source.py` only reaches freesound.org / cdn.freesound.org, checks the host, and needs no API key.
  - Supply chain at run time:
    - npm packages `remotion`/`@remotion/cli` 4.0.484, React 19, puppeteer (installed on demand by the capture script).
    - Remotion downloads its own headless Chrome.
    - Optional publishing via `UPLOAD_POST_API_KEY` (a third-party service).
  - The LOW finding (zod GHSA) is in a dev dependency and does not matter to us.
  - The README carries sponsor/referral links (apinebula, openlux); these are advertising.
- License:
  - Repo: Apache-2.0, commercial OK.
  - **It depends on Remotion**, which uses its own "Remotion License" (source-available, not OSI). It is free for individuals and companies with at most 3 employees. Larger companies need a paid Company License. It forbids selling or relicensing a derivative of Remotion.
  - BGM is from Mixkit (free licence): 1 track (`bgm-tech-house.mp3`) has no traceable source.
  - SFX from Freesound come under mixed CC licenses, some of them NC.
  - → commercial: **conditional**.
- Fit with our project:
  - Low. It is a skill for **product-promo / UI motion-graphics** videos (it captures web pages and animates them in React/Remotion). Our videos are narrated, idea → script → images → FFmpeg.
  - Using it would add Node, Remotion, Chrome and a second render engine, against SPEC §5 (one installer, no manual setup) and ADR-0004.
- How we may use it: **do not adopt as a runtime**. Allowed: read the shot-recipe cards (`references/shots/**`, Apache-2.0) as **ideas** for our own FFmpeg moves (push-in, beat cuts, speed ramp, flash cut), rewritten in our own code. Do not copy its BGM or SFX.
- Pin (reviewed): commit `4f563b92a0faa6d401ed67249c369609cc304c60` (2026-12-05).
