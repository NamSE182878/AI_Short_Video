---
name: new-template
description: Create a content pack (template) for a new video domain or style in configs/templates/. Use when the user wants a new kind of video ("thêm thể loại", "mẫu video cho lĩnh vực X", e.g. storytelling, product review, news, motivation).
---

# New content template

1. Ask (or infer from the request) the domain, audience, tone, typical length, language.
2. Copy `configs/templates/default.toml` to `configs/templates/<id>.toml`; `id` must equal
   the file name.
3. Fill `[script]` (tone, audience, `[[script.sections]]` with `share`/`guide`, `sentences_per_scene`,
   hooks, ending, rules, `banned_phrases`, `key_facts`, `[[script.ai_tells]]` (Vietnamese AI-sounding
   regex patterns, copy from default and adapt), `max_same_opening`, `examples` (+ 3–5 example scripts in
   `configs/examples/<id>/`, see its README; they must pass the script check) — see `context/script-quality.md`;
   hook examples must not reuse topics of `configs/eval/ideas.toml`), `[visuals]` (style, negative), `[subtitles]`,
   `[music]` (mood, volume). Add domain-specific rules, e.g.:
   - news/health/finance: no invented facts, numbers or quotes; neutral wording;
     health/finance must not read as professional advice
   - product review: no false claims; disclose sponsorship if any
   - stories: no real private people
4. Fonts and music moods must map to components in `registry/licenses.toml`.
5. Run the tests (`test_templates_load` checks the file parses and id matches).
6. Show the user the template in Vietnamese and ask if the tone/structure fits.
