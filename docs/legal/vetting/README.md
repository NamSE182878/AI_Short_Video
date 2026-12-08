# Báo cáo quét repo (vetting)

Mỗi repo/model bên ngoài phải có báo cáo ở đây **trước** khi clone, cài hoặc bật.
Tạo bằng skill `/vet-repo`. Commit ghim (pin) phải khớp với `.claude/settings.json`
(dev tools) hoặc `registry/licenses.toml` (thành phần sản phẩm).

## Thành phần sản phẩm (đi vào video / bản phát hành)

| Repo | Bảo mật | Thương mại | Báo cáo |
|---|---|---|---|
| ollama/ollama (+ Qwen3) | OK sau review | yes | [link](ollama__ollama.md) |
| SYSTRAN/faster-whisper | OK | yes | [link](SYSTRAN__faster-whisper.md) |
| SYSTRAN/faster-whisper 1.2.1 + `Systran/faster-whisper-small` (quét lại khi cài) | OK | yes (MIT) | [link](SYSTRAN__faster-whisper-2026-12-08.md) |
| OpenNMT/CTranslate2 4.9.2 (runtime của faster-whisper) | OK | yes (MIT) | [link](OpenNMT__CTranslate2.md) |
| hexgrad/kokoro | OK | yes (espeak-ng GPL → tiến trình riêng) | [link](hexgrad__kokoro.md) |
| pnnbao97/VieNeu-TTS | OK | **conditional — chưa được phép** | [link](pnnbao97__VieNeu-TTS.md) |
| pnnbao97/VieNeu-TTS **v3 Turbo** (gói `vieneu` 3.8.7) + MOSS-Audio-Tokenizer-Nano | OK | conditional — **tác giả ghi rõ được dùng thương mại** giọng có sẵn + audio tạo ra; dữ liệu huấn luyện không công khai | [link](pnnbao97__VieNeu-TTS-v3.md) |
| pnnbao97/sea-g2p (chuyển chữ → âm cho VieNeu v3) | OK | yes (Apache-2.0, không dùng espeak) | [link](pnnbao97__sea-g2p.md) |
| modelscope/FunASR | OK sau review | conditional | [link](modelscope__FunASR.md) |
| comfyanonymous/ComfyUI | OK | conditional (GPL) | [link](comfyanonymous__ComfyUI.md) |
| Comfy-Org/ComfyUI (repo đã chuyển) — cài tag v0.47.0 + `stabilityai/sdxl-base-1.0` | OK | conditional (GPL; SDXL OpenRAIL++) | [link](Comfy-Org__ComfyUI-2026-12-08.md) |

## Công cụ phát triển (chỉ dùng khi code, không phát hành)

| Repo | Pin | Trạng thái | Báo cáo |
|---|---|---|---|
| anthropics/skills | `c82f95b` | bật `example-skills` | [link](anthropics__skills.md) |
| anthropics/claude-for-legal | `4a6c651` | bật 5 plugin pháp lý | [link](anthropics__claude-for-legal.md) |
| JuliusBrussee/caveman | `853c0af` | bật | [link](JuliusBrussee__caveman.md) |
| garrytan/gstack | `494c06d` | **bật** — cài cấp máy (`~/.claude/skills/gstack`), skill `/gstack-*` | [link](garrytan__gstack.md) |
| blader/humanizer | `a32f244` (v4.0.0) | **chưa cài** — MIT, OK; dùng ý tưởng cho luật viết kịch bản tiếng Việt | [link](blader__humanizer.md) |
| Vincentwei1021/video-shotcraft | `4f563b9` | **không cài** — Apache-2.0 nhưng chạy trên Remotion (giấy phép riêng, có điều kiện); chỉ lấy ý tưởng chuyển cảnh | [link](Vincentwei1021__video-shotcraft.md) |

Cập nhật lên commit mới = quét lại bằng `/vet-repo`, rồi đổi `ref` trong `.claude/settings.json`.
