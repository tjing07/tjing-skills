---
name: explainer-video-studio
description: Produce polished explainer and knowledge short videos (9:16 vertical or 16:9 horizontal, 1080p 30fps MP4) with a hybrid pipeline—Doubao CLI (doubao) AI illustrations for people/scenes, deterministic HTML5/SVG motion graphics for charts/text/diagrams, timeline-synced edge-tts Chinese voiceover, procedural DSP BGM & SFX, a borderless top multi-chapter live-filling progress bar, Puppeteer headless Chrome frame capture, and FFmpeg streaming encode. Optional deliverables: a 3:4 cover PNG and pitch-preserved voice-speed variants (1.2x/1.3x). Use when the user asks to create a科普/心理学/逻辑思维/科普动画/知识解说/亲子教育短视频.
disable-model-invocation: true
---

# Explainer Video Studio

Generate broadcast-clean explainer videos locally: **AI illustrations for anything human or scenic, SVG for everything analytical**, with crisp Chinese typography and millisecond audio-visual sync. No GPU required.

Read `references/design-system.md` before writing `video.html`. Resolve all bundled paths relative to this skill directory (parent of `SKILL.md`).

## Requirements

- Python 3 with `edge-tts` and `numpy`
- Node.js with `puppeteer-core` (or `puppeteer`) and local Chrome/Edge
- `ffmpeg` and `ffprobe` on `PATH`
- **Doubao CLI** (`doubao`, logged in via `doubao login`) for AI illustration assets — required whenever the video shows people, animals, objects, or scenes. If Doubao is unavailable, say so and fall back to SVG-only visuals (never fake people out of SVG primitives).
- **Restricted networks**: if npm or edge-tts fail with TLS resets, route through the OS proxy. `scutil --proxy` (macOS) prints it; npm needs explicit `--proxy http://host:port --https-proxy http://host:port`; edge-tts ignores proxy environment variables, so inject `edge_tts.Communicate(..., proxy="http://host:port")` (a thin wrapper around `gen_voice.py` is enough). Read host and port at run time — they drift.

## Visual Asset Split (non-negotiable)

| Use **AI image** (doubao CLI) | Use **SVG** |
| --- | --- |
| Children, parents, teachers, faces, hands, emotions | Charts, bars, timelines, flow diagrams, arrows |
| Animals, food, toys, rooms, everyday scenes | Text, labels, pills, badges, numbers, formulas |
| Character mascots, emotion close-ups | Icons, geometric decorations, blobs, progress indicators |

> If a viewer would describe it as "a drawing of a person", it must be an AI image. Hand-built SVG people look cheap and are not acceptable in this skill.

## 6-Phase Production Workflow

Create a dedicated project directory `<project_dir>` in the current workspace (e.g. `marshmallow_test/`).

### Phase 1 — Script & Voiceover Timeline (`script.json` → `voice.wav` + `timeline.json`)

1. Choose the theme preset from `references/design-system.md`:
   - **Kids / Parents / Child Psychology / Warm Education** → `warm-storybook` (`zh-CN-XiaoxiaoNeural`, `rate: "+8%"`, warm cream & pastel palette, C-major kalimba/music-box BGM).
   - **Logic / Cognitive Bias / Finance / Tech / Adults** → `minimal-editorial` (`zh-CN-YunjianNeural`, `rate: "+12%"`, crisp light-slate palette, A-minor marimba/tick BGM).
2. **Open with a hook** (short-video platforms): the first ~3 seconds decide retention. Lead with a contrarian conclusion that carries stakes plus a question — e.g. "夸孩子“真聪明”，其实是在害他。为什么？" — then prove it. Advice-only openers ("别再夸孩子聪明了") read as nagging, not suspense: state the consequence. Keep the hook ≤ 3 s at the delivered speed and give it its own visual beat (what parents say in cream, the consequence in red/gold, a warning badge, then the question). Never open with a slow declarative sentence like "某大学做过一个实验".
3. Structure the script into **4–5 crisp chapters** (typically 16–20 spoken lines after the hook, ~60–90 seconds total). Keep chapter names to **4 Chinese characters** so they fit evenly in the top chapter progress bar.
4. Write `<project_dir>/script.json` following the schema in `references/design-system.md`. Mark 4–5 key takeaway lines with `"style": "gold"` + split `sub1`/`sub2` for dramatic 2-line golden punchline subtitles. The hook is one extra line at the front of `lines` (`act: 1`, its own `id` — ids need not be sequential).
5. Run the bundled voiceover & timeline generator:

```bash
python "<SKILL_DIR>/scripts/gen_voice.py" --project "<project_dir>"
```

This generates `voice_clips/`, `voice.wav`, `timeline.json`, and `timeline.js` (with exact millisecond `start`/`end` for every line and chapter).

### Phase 2 — Procedural BGM & Synced SFX (`master_audio.wav`)

Run the bundled DSP audio mixer (zero copyright issues, automatically synced to chapter transitions, golden punchlines, and any custom `sfx` cues in `script.json`):

```bash
python "<SKILL_DIR>/scripts/gen_audio_mix.py" --project "<project_dir>"
```

**Check the bed before rendering.** `gen_audio_mix.py` places the music roughly 10 dB under the voice with no ducking, which many viewers read as "no music at all". Measure voice vs bed (RMS) and tell the user the numbers before rendering. If the music has to be audible, use a ducked bed instead of only raising the level:

```bash
python "<SKILL_DIR>/scripts/mix_bgm_ducked.py" --project "<project_dir>" --mood piano-guitar --bgm-db -33 --duck-db 7
```

`--bgm-db` is the bed level in the pauses, `--duck-db` how far it drops under speech (`--mood kalimba` reuses the bundled bed with ducking). Start conservative — 15–19 dB under the voice while speaking — and let the user tune; louder beds were rejected in practice.

### Phase 3 — AI Illustration Assets via Doubao CLI (`assets.json` → `assets/*.png` + `assets.js`)

1. Decide the asset list **from the script**: for every chapter, note which people/scenes/objects appear. Typical budget: **4–8 assets** per 60–90s video (one main character + a few variations + 2–3 scene props).
2. Write `<project_dir>/assets.json` (schema: `references/design-system.md` §6). Use **one shared `style` string** for the whole project — this is what keeps all characters visually consistent. Prompt for a **pure white background**, centered subject, no text/watermark.
3. Generate (parallel, slow — measured ≈5–8 min per image, so **start this phase before writing `video.html`** and keep working while it runs):

```bash
python "<SKILL_DIR>/scripts/gen_assets.py" --project "<project_dir>" --jobs 3
```

Useful flags: `--dry-run` (print prompts only), `--only id1,id2`, `--force` (regenerate), `--timeout 900`, `--no-cutout`, `--cutout-tolerance 12` (use when a cutout ate into a white shirt).

The script checks `doubao auth status`, skips assets that already exist, waits for each image to be written, converts every white-background image into a **real transparent PNG** (border-connected light/low-chroma flood fill, numpy + ffmpeg), then writes `assets/manifest.json` and `assets.js` (`window.__ASSETS__`).

4. **Inspect every generated PNG** with the `read` tool before using it. Regenerate (`--force --only <id>`) any asset that has: baked-in text/watermarks, cropped subject, wrong style, inconsistent character, or a non-white background.
5. If Doubao fails or is not logged in, stop and tell the user — do not silently substitute SVG people.

### Phase 4 — Deterministic HTML5 + SVG + AI Image Motion Graphics (`<project_dir>/video.html`)

Build `<project_dir>/video.html` following `references/design-system.md`:

- Default resolution: **9:16 vertical `1080 × 1920`** (unless user asks for 16:9).
- Load `<script src="timeline.js"></script>` and, when assets exist, `<script src="assets.js"></script>`.
- **Top bar**: borderless, gap-separated **multi-chapter live-filling progress bar** built directly from `window.__TIMELINE__.chapters` (no white outer container, gaps ≤ 12px, active segment glows; no top-left channel text, no bottom progress bar, no bottom-right character unless explicitly requested).
- **AI images**: transparent PNGs with `filter: drop-shadow(...)` for a real subject shadow, animated only via `transform`/`opacity` (entrance scale-up, idle float). Never put `filter` and `mix-blend-mode` on the same element — Chrome then disables blending and a white box shows. Create every `<img>`/`<image>` at load time and expose `window.__READY__` (see design-system §4.1) so the renderer waits for decoding.
- **Borderless tonal styling**: Never use heavy black cartoon borders on cards, tables, or pills. Separate tables, comparison rows, and tiles with soft tinted background colors and gentle drop shadows.
- **Full vertical balance**: Fill `y: 185..1445` with rich, animated content tailored to each chapter (AI character illustrations + SVG diagrams: animated bar charts, neural networks, split comparison tables, flipping sample grids, sprouting plants)—avoid leaving empty gaps above the subtitles.
- **Deterministic clock**: Expose `window.renderAt(t)` driven purely by `t` (seconds) and `window.__TIMELINE__`. Never rely on CSS animations or `requestAnimationFrame`.
- **Clean SVG subtitles**: Use SVG `<text paint-order="stroke fill">` with gradient fills and auto-wrapping at Chinese punctuation (`≤ 15` chars per line in 9:16).
- **Speed variants**: declare `const SPEED = 1.0; const K = 1 / SPEED;` and multiply every **speech-synced** offset (bubble pops, option highlights, curve growth, phrase swaps) by `K` — structural entrances stay unscaled (design-system §10).

### Phase 5 — Mandatory Visual QA Gate (`--preview`)

Never render the full 2,000+ frame MP4 blind. First capture one 1080p PNG per chapter (~4 seconds):

```bash
node "<SKILL_DIR>/scripts/render_video.mjs" --project "<project_dir>" --preview
```

Inspect **every** PNG in `<project_dir>/previews/` using the `read` tool. Check for:
- Text touching or overflowing pill/card edges
- Elements overlapping each other or the subtitle zone
- Large dead vertical whitespace
- Top chapter progress bar: no white outer frame, tight gaps, correct fill/glow state across early, mid, and late chapters
- AI images: no visible white box edges, no cropped subjects, consistent style, no watermarks

Fix any visual flaws in `video.html` and re-run `--preview` until every chapter looks spotless.

The 68%-of-chapter shot shows neither the opening nor the speech-synced beats, so capture those too:

```bash
node "<SKILL_DIR>/scripts/render_video.mjs" --project "<project_dir>" --preview --times 0.7,1.5,2.5
```

Use the opening frames whenever the script has a hook, plus at least one beat per chapter (the moment a bubble pops, an option highlights, a curve grows), and confirm every AI image is inside the frame at its beat.

### Phase 6 — Full 30fps Streaming Render & Delivery

Render the full MP4 (pipes JPEG frames directly to FFmpeg stdin—zero disk clutter, ~3–5 minutes for an 80s 1080p video):

```bash
node "<SKILL_DIR>/scripts/render_video.mjs" --project "<project_dir>" --out "<topic>_9x16.mp4"
```

Verify the final MP4 with `ffprobe` (`width`, `height`, `duration`, both video and audio streams present). If running inside a Herdr/Alma pane (`HERDR_ENV`, `HERDR_PANE_ID`, or `HC_TERMINAL_ID` is set), deliver the final MP4 directly to the user using the `alma-send-file` skill.

## Optional Deliverables

### 3:4 封面 (`cover.html` → `cover_3x4.png`)

Every short video needs a cover. Build `<project_dir>/cover.html` as a **static** page (no `renderAt` clock — build the whole scene once at load) following `references/design-system.md` §9, reusing the project's `assets.js` illustrations, then:

```bash
node "<SKILL_DIR>/scripts/render_cover.mjs" --project "<project_dir>"
```

Default output is `cover_3x4.png` at **1242 × 1656** (exactly 3:4 — the common 小红书 / 抖音 cover size); pass `--width 1080 --height 1440` for other 3:4 sizes. Read the PNG before delivering: one bold title (≤ 2 lines), 1–2 hero images, at most one short label per image, readable at thumbnail size. No chapter bar, no subtitles, no explanatory banners.

### 语音倍速版本 (e.g. 1.2x)

`video.html` declares the speed constant and multiplies speech-synced offsets by `K` (§10). Build a variant locally — no TTS call, the cached clips are time-stretched with `atempo` (pitch preserved), SFX offsets scale, BGM keeps its tempo, pauses stay unchanged:

```bash
python "<SKILL_DIR>/scripts/make_speed_variant.py" --project "<project_dir>" --speed 1.2
node "<SKILL_DIR>/scripts/render_video.mjs" --project "<project_dir>" --preview   # verify sync points first
node "<SKILL_DIR>/scripts/render_video.mjs" --project "<project_dir>" --out "<topic>_9x16_1.2x.mp4"
```

The script keeps the 1.0x baseline in `<project_dir>/backup_1x/` and restores it before every run, so variants are repeatable and `--speed 1.0` returns to the baseline. Keep the 1.0x MP4 and deliver variants as separate files. Recommended range is 1.1–1.3; above ~1.4 re-synthesize with a higher edge-tts `rate` instead of time-stretching.

Content edits made while the project is in a variant state are overwritten on the next run (`script.json` and `voice_clips/` come from `backup_1x/`) — make script changes at the 1.0x baseline or update `backup_1x/` in the same step. When reporting a variant, state the baseline (× the current voice vs × normal speech).
