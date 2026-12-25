---
name: explainer-video-studio
description: Produce polished 2D vector explainer and knowledge short videos (9:16 vertical or 16:9 horizontal, 1080p 30fps MP4) using pure code—timeline-synced edge-tts Chinese voiceover, procedural DSP BGM & SFX, deterministic HTML5/SVG motion graphics with a top multi-chapter live-filling progress bar, Puppeteer headless Chrome frame capture, and FFmpeg streaming encode. Use when the user asks to create a科普/心理学/逻辑思维/科普动画/知识解说/亲子教育短视频 without AI image or AI video generators.
disable-model-invocation: true
---

# Explainer Video Studio

Generate broadcast-clean 2D vector explainer videos locally with zero AI image/video generation, zero GPU requirement, crisp Chinese typography, and millisecond audio-visual sync.

Read `references/design-system.md` before writing `video.html`. Resolve all bundled paths relative to this skill directory (parent of `SKILL.md`).

## Requirements

- Python 3 with `edge-tts` and `numpy`
- Node.js with `puppeteer-core` (or `puppeteer`) and local Chrome/Edge
- `ffmpeg` and `ffprobe` on `PATH`

## 5-Phase Production Workflow

Create a dedicated project directory `<project_dir>` in the current workspace (e.g. `marshmallow_test/`).

### Phase 1 — Script & Voiceover Timeline (`script.json` → `voice.wav` + `timeline.json`)

1. Choose the theme preset from `references/design-system.md`:
   - **Kids / Parents / Child Psychology / Warm Education** → `warm-storybook` (`zh-CN-XiaoxiaoNeural`, `rate: "+8%"`, warm cream & pastel palette, C-major kalimba/music-box BGM).
   - **Logic / Cognitive Bias / Finance / Tech / Adults** → `minimal-editorial` (`zh-CN-YunjianNeural`, `rate: "+12%"`, crisp light-slate palette, A-minor marimba/tick BGM).
2. Structure the script into **4–5 crisp chapters** (typically 16–20 spoken lines, ~60–90 seconds total). Keep chapter names to **4 Chinese characters** so they fit evenly in the top chapter progress bar.
3. Write `<project_dir>/script.json` following the schema in `references/design-system.md`. Mark 4–5 key takeaway lines with `"style": "gold"` + split `sub1`/`sub2` for dramatic 2-line golden punchline subtitles.
4. Run the bundled voiceover & timeline generator:

```bash
python "<SKILL_DIR>/scripts/gen_voice.py" --project "<project_dir>"
```

This generates `voice_clips/`, `voice.wav`, `timeline.json`, and `timeline.js` (with exact millisecond `start`/`end` for every line and chapter).

### Phase 2 — Procedural BGM & Synced SFX (`master_audio.wav`)

Run the bundled DSP audio mixer (zero copyright issues, automatically synced to chapter transitions, golden punchlines, and any custom `sfx` cues in `script.json`):

```bash
python "<SKILL_DIR>/scripts/gen_audio_mix.py" --project "<project_dir>"
```

### Phase 3 — Deterministic HTML5 + SVG Motion Graphics (`<project_dir>/video.html`)

Build `<project_dir>/video.html` following `references/design-system.md`:

- Default resolution: **9:16 vertical `1080 × 1920`** (unless user asks for 16:9).
- **Top bar**: Full-width horizontal segmented **multi-chapter live-filling progress bar** built directly from `window.__TIMELINE__.chapters` (no top-left channel text, no bottom progress bar, no bottom-right character unless explicitly requested).
- **Borderless tonal styling**: Never use heavy black cartoon borders on cards, tables, or pills. Separate tables, comparison rows, and tiles with soft tinted background colors and gentle drop shadows.
- **Full vertical balance**: Fill `y: 185..1445` with rich, animated bespoke SVG diagrams tailored to each chapter (e.g., interactive puzzles, animated bar charts, neural networks, split comparison tables, flipping sample grids, sprouting plants)—avoid leaving empty gaps above the subtitles.
- **Deterministic clock**: Expose `window.renderAt(t)` driven purely by `t` (seconds) and `window.__TIMELINE__`. Never rely on CSS animations or `requestAnimationFrame`.
- **Clean SVG subtitles**: Use SVG `<text paint-order="stroke fill">` with gradient fills and auto-wrapping at Chinese punctuation (`≤ 15` chars per line in 9:16).

### Phase 4 — Mandatory Visual QA Gate (`--preview`)

Never render the full 2,000+ frame MP4 blind. First capture one 1080p PNG per chapter (~4 seconds):

```bash
node "<SKILL_DIR>/scripts/render_video.mjs" --project "<project_dir>" --preview
```

Inspect **every** PNG in `<project_dir>/previews/` using the `read` tool. Check for:
- Text touching or overflowing pill/card edges
- Elements overlapping each other or the subtitle zone
- Large dead vertical whitespace
- Top chapter progress bar clipping/alignment across early, mid, and late chapters

Fix any visual flaws in `video.html` and re-run `--preview` until every chapter looks spotless.

### Phase 5 — Full 30fps Streaming Render & Delivery

Render the full MP4 (pipes JPEG frames directly to FFmpeg stdin—zero disk clutter, ~3–5 minutes for an 80s 1080p video):

```bash
node "<SKILL_DIR>/scripts/render_video.mjs" --project "<project_dir>" --out "<topic>_9x16.mp4"
```

Verify the final MP4 with `ffprobe` (`width`, `height`, `duration`, both video and audio streams present). If running inside a Herdr/Alma pane (`HERDR_ENV`, `HERDR_PANE_ID`, or `HC_TERMINAL_ID` is set), deliver the final MP4 directly to the user using the `alma-send-file` skill.
