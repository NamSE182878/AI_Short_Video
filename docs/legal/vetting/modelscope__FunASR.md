# Vetting report: modelscope/FunASR

- Checked: 2026-12-07T20:39:09 UTC (automated, pre-clone, no code executed)
- Security verdict: **REVIEW**
- Repo license: **MIT** · commercial: **yes** · permissive
- Stars 21238 · forks 2154 · open issues 71 · owner Organization
- Created 2022-11-24 · last push 2026-12-07 · archived False · fork False
- Files scanned 400 · skipped 1399 · dependencies 59
- License-like files: LICENSE, MODEL_LICENSE
- HF `FunAudioLLM/SenseVoiceSmall`: license **other** · commercial **unknown** (no standard license; read the file manually (license_name: model-license)) · gated False · safetensors 0 · pickle 1 · downloads 25727
- HF `FunAudioLLM/Fun-ASR-Nano-2512`: license **apache-2.0** · commercial **yes** (permissive) · gated False · safetensors 0 · pickle 1 · downloads 3068

## Findings

### MEDIUM (4)
- [prebuilt-binary] `runtime/android/AndroidClient/gradle/wrapper/gradle-wrapper.jar` binary cannot be audited
- [setup-side-effects] `setup.py:23` setup.py uses network/subprocess — `"requests",`
- [npm-install-hook] `integrations/openclaw/package.json:62` npm install hook runs code — `"install": {`
- [long-base64] `tests/test_load_audio_bytes.py:53` very long base64-like blob — `"//NIxAAa0LJcBVlIABsLTlpy05ZMsmWnLloB0Uy2BhEGUUDiEXzRhOvE88TrdOJY1lDSQMoYBCIAFBGIO4CYJgHAGBsEw2TtwUQIECBBBwnB8H8oGJTlA/wcOYgB/WDhzIA/wI7n+jhgHz+BDnfg+BAQBDB//B8`

### LOW (20)
- [official-installer] `runtime/deploy_tools/funasr-runtime-deploy-offline-cpu-en.sh:873` official installer piped to a shell — `DOCKER_INSTALL_CMD="curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"`
- [official-installer] `runtime/deploy_tools/funasr-runtime-deploy-offline-cpu-en.sh:882` official installer piped to a shell — `DOCKER_INSTALL_CMD="curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"`
- [official-installer] `runtime/deploy_tools/funasr-runtime-deploy-offline-cpu-zh.sh:925` official installer piped to a shell — `DOCKER_INSTALL_CMD="curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"`
- [official-installer] `runtime/deploy_tools/funasr-runtime-deploy-offline-cpu-zh.sh:934` official installer piped to a shell — `DOCKER_INSTALL_CMD="curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"`
- [official-installer] `runtime/deploy_tools/funasr-runtime-deploy-online-cpu-zh.sh:873` official installer piped to a shell — `DOCKER_INSTALL_CMD="curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"`
- [official-installer] `runtime/deploy_tools/funasr-runtime-deploy-online-cpu-zh.sh:882` official installer piped to a shell — `DOCKER_INSTALL_CMD="curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"`
- [official-installer] `runtime/deploy_tools/install_docker.sh:36` official installer piped to a shell — `DOCKER_INSTALL_CMD="curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"`
- [official-installer] `runtime/deploy_tools/install_docker.sh:45` official installer piped to a shell — `DOCKER_INSTALL_CMD="curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun"`
- [unsafe-pickle] `tests/test_fun_asr_nano_lora_injection.py:261` loads pickle data (runs code if the file is untrusted) — `fresh.load_state_dict(torch.load(ckpt_path))`
- [unsafe-pickle] `tests/test_qwen_audio_jev_vllm_precision.py:114` loads pickle data (runs code if the file is untrusted) — `ref = torch.load(destination / (case + ".pt"), map_location="cpu", weights_only=True)`
- [trust-remote-code] `tests_models/test_fun_asr_nano_spk.py:13` executes code shipped inside a model repo — `trust_remote_code=True,`
- [osv-vuln] PyPI:pytest==8.4.1: 2 known vulns — `GHSA-6w46-j5rx-g56g, PYSEC-2026-1845`
- [osv-vuln] npm:@babel/core==7.17.10: 1 known vulns — `GHSA-4x5r-pxfx-6jf8`
- [osv-vuln] npm:axios==0.19.2: 25 known vulns — `GHSA-3g43-6gmg-66jw, GHSA-3p68-rc4w-qgx5, GHSA-43fc-jf86-j433, GHSA-4w2v-q235-vp99, GHSA-5c9x-8gcm-mpgx`
- [osv-vuln] npm:mockjs==1.1.0: 1 known vulns — `GHSA-mh8j-9jvh-gjf6`
- [osv-vuln] npm:swiper==5.4.5: 1 known vulns — `GHSA-p3hc-fv2j-rp68`
- [osv-vuln] npm:vitest==4.1.10: 1 known vulns — `GHSA-82fw-gwwq-j7x9`
- [osv-vuln] npm:vue==2.6.14: 1 known vulns — `GHSA-5j4c-8p2g-v4jx`
- [osv-vuln] npm:vue-template-compiler==2.6.14: 1 known vulns — `GHSA-g3ch-rx76-35fx`
- [osv-vuln] npm:ws==8.21.1: 1 known vulns — `GHSA-37g9-w4hg-h9qr`

## Review notes (2026-12-08)

- Security: **REVIEW → acceptable.** HIGH hits were `curl https://get.docker.com | bash` in
  server deploy scripts (official Docker installer; now `official-installer`). MEDIUM items
  checked: standard `gradle-wrapper.jar` (Android demo), `requests` listed as a dependency in
  `setup.py`, an npm hook in `integrations/openclaw` (not used), base64 blob in a test is MP3
  audio data. We would use only the Python package, not deploy scripts.
- License: code MIT. Weights use **"FunASR Model Open Source License v1.1"** (MODEL_LICENSE):
  use/modify/share allowed; **attribution and model names must be kept**; licence ends
  automatically on "denigration" of the software; Alibaba may revise terms unilaterally;
  provided "for reference and learning purposes" (disclaimer). → commercial **conditional**.
- `FunAudioLLM/SenseVoiceSmall`: custom licence ("model-license") → conditional, see above.
  `FunAudioLLM/Fun-ASR-Nano-2512`: tagged Apache-2.0. Both ship pickle weights.
- Compared with faster-whisper (MIT code + MIT weights, clean scan) FunASR carries more licence
  risk. Recommendation: **faster-whisper as default**, FunASR optional (e.g. if Vietnamese
  accuracy is clearly better in our tests).
