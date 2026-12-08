# Vetting report: pnnbao97/VieNeu-TTS

- Checked: 2026-12-08T14:44:45 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **Apache-2.0** · commercial: **yes** · permissive
- Stars 3769 · forks 1133 · open issues 13 · owner User
- Created 2025-10-28 · last push 2026-12-08 · archived False · fork False
- Files scanned 92 · skipped 0 · dependencies 182
- License-like files: LICENSE, NOTICE
- HF `pnnbao-ump/VieNeu-TTS-v3-Turbo`: license **apache-2.0** · commercial **yes** (permissive) · gated False · safetensors 2 · pickle 0 · downloads 2446377
- HF `OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano`: license **apache-2.0** · commercial **yes** (permissive) · gated False · safetensors 1 · pickle 0 · downloads 299248

## Findings

### LOW (34)
- [pickle-file] `src/vieneu/assets/samples/Bình (nam miền Bắc).pt` 6 pickle-format files (prefer safetensors), e.g.
- [official-installer] `Makefile:60` official installer piped to a shell — `powershell -c "irm https://astral.sh/uv/install.ps1 | iex" || { echo -e "$${C_RED}[ERROR] Install failed.$${C_RESET}"; exit 1; }; \`
- [official-installer] `Makefile:63` official installer piped to a shell — `curl -LsSf https://astral.sh/uv/install.sh | sh || { echo -e "$${C_RED}[ERROR] Install failed.$${C_RESET}"; exit 1; }; \`
- [official-installer] `Makefile:77` official installer piped to a shell — `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"; \`
- [direct-url-dep] `requirements_xpu.txt` dependency bypasses the package index — `--extra-index-url https://download.pytorch.org/whl/xpu`
- [trust-remote-code] `apps/gradio_main.py:421` executes code shipped inside a model repo — `# older releases always pass trust_remote_code=True, so a typed-in repo`
- [trust-remote-code] `finetune/merge_lora.py:40` executes code shipped inside a model repo — `tokenizer = AutoTokenizer.from_pretrained(args.base, subfolder=args.subfolder or "", trust_remote_code=True)`
- [trust-remote-code] `finetune/train_lora.py:106` executes code shipped inside a model repo — `tokenizer = AutoTokenizer.from_pretrained(args.base, subfolder=args.subfolder or "", trust_remote_code=True)`
- [trust-remote-code] `tests/test_trust_remote_code.py:1` executes code shipped inside a model repo — `"""No loader may hardcode ''trust_remote_code=True'' (GHSA-v89x-433c-4w5r).`
- [trust-remote-code] `tests/test_trust_remote_code.py:26` executes code shipped inside a model repo — `assert not bad, f"hardcoded trust_remote_code=True: {bad}"`
- [trust-remote-code] `src/vieneu/_v3_turbo_engine/inference_v3_turbo.py:44` executes code shipped inside a model repo — `# auto_map), so it is loaded with trust_remote_code=True by exact repo id. Any other`
- [osv-vuln] PyPI:accelerate==1.12.0: 2 known vulns — `GHSA-4j2p-28q2-5m79, PYSEC-2026-3804`
- [osv-vuln] PyPI:aiohttp==3.13.1: 98 known vulns — `GHSA-24c4-3p7v-29cm, GHSA-28qf-cpwq-vmc2, GHSA-2fqr-mr3j-6wp8, GHSA-2g87-pp6c-29x5, GHSA-2vrm-gr82-f7m5`
- [osv-vuln] PyPI:anyio==4.11.0: 4 known vulns — `GHSA-5p39-cfhj-2xmp, GHSA-82r6-8w77-94w6, PYSEC-2026-4024, PYSEC-2026-4025`
- [osv-vuln] PyPI:brotli==1.1.0: 4 known vulns — `GHSA-2qfp-q593-8484, GHSA-9v8h-qqgm-4m35, PYSEC-2026-2401, PYSEC-2026-4322`
- [osv-vuln] PyPI:certifi==2025.10.5: 2 known vulns — `GHSA-6q48-6c7w-9gw2, PYSEC-2026-4320`
- [osv-vuln] PyPI:datasets==4.3.0: 2 known vulns — `GHSA-379c-qx7v-6h59, PYSEC-2026-3716`
- [osv-vuln] PyPI:filelock==3.20.0: 33 known vulns — `GHSA-22wc-j8c9-7gxg, GHSA-386w-3w6q-9c53, GHSA-57mc-wxv7-332q, GHSA-5qxg-3g64-7g62, GHSA-69hj-f68j-2879`
- [osv-vuln] PyPI:fsspec==2025.9.0: 2 known vulns — `GHSA-27vj-qcqg-25rc, PYSEC-2026-4217`
- [osv-vuln] PyPI:gradio==5.49.1: 14 known vulns — `GHSA-39mp-8hj3-5c49, GHSA-6655-8ph2-63j3, GHSA-7hp7-4p35-3cx2, GHSA-h3h8-3v2v-rg7m, GHSA-j36p-7w88-g82j`
- [osv-vuln] PyPI:idna==3.11: 2 known vulns — `GHSA-65pc-fj4g-8rjx, PYSEC-2026-215`
- [osv-vuln] PyPI:lxml==6.0.2: 2 known vulns — `GHSA-vfmq-68hx-4jfw, PYSEC-2026-87`
- [osv-vuln] PyPI:msgpack==1.1.2: 3 known vulns — `GHSA-6v7p-g79w-8964, GHSA-j586-36cw-2gc2, PYSEC-2026-3625`
- [osv-vuln] PyPI:multidict==6.7.0: 2 known vulns — `GHSA-54p9-h82j-f925, PYSEC-2026-4244`
- [osv-vuln] PyPI:orjson==3.11.4: 2 known vulns — `GHSA-hx9q-6w63-j58v, PYSEC-2026-107`
- … 9 more

## Review notes (2026-12-08)

- Re-vet for roadmap 1.3: the package is now `vieneu` 3.8.7 on PyPI, default model
  **v3 Turbo** (48 kHz, 25 preset voices), codec `OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano`
  (Apache-2.0, 0.09 GB), phonemizer `sea-g2p` (Apache-2.0, no espeak — see its report).
- Security: OK, no HIGH/MEDIUM findings.
- Model card FAQ (read 2026-12-08 at huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo): the
  Apache-2.0 license covers the weights, ONNX exports and **preset-voice assets**; audio
  generated with the preset voices **may be used in commercial and monetized content**; the
  speakers behind the preset voices granted rights and consent for AI training and synthetic
  speech. The training corpus `VieNeu-TTS-10k-ENVI` is gated and its pipeline not disclosed.
- Verdict: **conditional, usable commercially on the author's public statement**; residual risk
  = undisclosed training data. Keep a copy/screenshot of the model card FAQ as evidence before
  a commercial release; still ask the author in writing (owner action).
- Remote code: the MOSS codec repo ships Python files loaded with `trust_remote_code` on the
  PyTorch path. Use the **ONNX/CPU path** (torch-free) first — PyTorch is never imported there.
- Runtime deps (PyPI metadata): onnxruntime MIT, gradio Apache-2.0 (pulled in but not run —
  known CVEs, never start its UI), librosa ISC, numba BSD, soundfile BSD, kaldi-native-fbank
  Apache-2.0, **soxr LGPL-2.1+** (unmodified dynamic library — OK, keep notice).
