# Vetting report: OpenNMT/CTranslate2

- Checked: 2026-12-08T15:08:23 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **MIT** · commercial: **yes** · permissive
- Stars 4784 · forks 569 · open issues 279 · owner Organization
- Created 2019-09-23 · last push 2026-12-08 · archived False · fork False
- Files scanned 97 · skipped 0 · dependencies 37
- License-like files: LICENSE

## Findings

### LOW (13)
- [pickle-file] `tests/data/models/v1/aren-transliteration-i16/model.bin` pickle-format file (prefer safetensors)
- [pickle-file] `tests/data/models/v1/aren-transliteration/model.bin` pickle-format file (prefer safetensors)
- [pickle-file] `tests/data/models/v2/aren-transliteration-i16/model.bin` pickle-format file (prefer safetensors)
- [pickle-file] `tests/data/models/v2/aren-transliteration-i8/model.bin` pickle-format file (prefer safetensors)
- [pickle-file] `tests/data/models/v2/aren-transliteration/model.bin` pickle-format file (prefer safetensors)
- [unsafe-pickle] `python/ctranslate2/converters/fairseq.py:153` loads pickle data (runs code if the file is untrusted) — `checkpoint = torch.load(`
- [unsafe-pickle] `python/ctranslate2/converters/opennmt_py.py:180` loads pickle data (runs code if the file is untrusted) — `checkpoint = torch.load(`
- [unsafe-pickle] `python/ctranslate2/converters/transformers.py:240` loads pickle data (runs code if the file is untrusted) — `activation_scales = torch.load(`
- [unsafe-pickle] `tools/benchmark/opennmt_ende_wmt14/opennmt_py/convertv2_v3.py:53` loads pickle data (runs code if the file is untrusted) — `checkpoint = torch.load(opt.v2model, map_location="cpu")`
- [osv-vuln] PyPI:torch==2.12: 1 known vulns — `GHSA-rrmf-rvhw-rf47`
- [osv-vuln] PyPI:transformers==4.31.*: 52 known vulns — `GHSA-282v-666c-3fvg, GHSA-29pf-2h5f-8g72, GHSA-37mw-44qp-f5jm, GHSA-37q5-v5qm-c9v8, GHSA-3863-2447-669p`
- [osv-vuln] PyPI:transformers==4.40.*: 52 known vulns — `GHSA-282v-666c-3fvg, GHSA-29pf-2h5f-8g72, GHSA-37mw-44qp-f5jm, GHSA-37q5-v5qm-c9v8, GHSA-3863-2447-669p`
- [osv-vuln] PyPI:transformers==5.24.0.*: 52 known vulns — `GHSA-282v-666c-3fvg, GHSA-29pf-2h5f-8g72, GHSA-37mw-44qp-f5jm, GHSA-37q5-v5qm-c9v8, GHSA-3863-2447-669p`

### INFO (7)
- [submodule] submodule https://github.com/jarro2783/cxxopts.git: vet it separately
- [submodule] submodule https://github.com/NVIDIA/cccl.git: vet it separately
- [submodule] submodule https://github.com/google/googletest.git: vet it separately
- [submodule] submodule https://github.com/google/cpu_features.git: vet it separately
- [submodule] submodule https://github.com/gabime/spdlog.git: vet it separately
- [submodule] submodule https://github.com/google/ruy.git: vet it separately
- [submodule] submodule https://github.com/NVIDIA/cutlass.git: vet it separately
