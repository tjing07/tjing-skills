# Explainer Video Visual Design System & Templates

## 1. Core Layout Rules (Default: 9:16 Vertical `1080 × 1920`)

- **No heavy black cartoon borders** on cards, tables, pills, or containers. Differentiate panels, rows, and table cells using **soft tonal background colors + subtle elevation shadows** (`feDropShadow` with low opacity `0.09–0.13`).
- **No bottom timeline bar, no bottom-right avatar/ghost**, unless the user explicitly asks for one.
- **Full-height vertical balance (avoid large empty bottom gaps!)**:
  - Top chapter progress bar: `y: 56..132` (`height: 76px`, `left/right: 48px`)
  - Hero visual stage (cards, diagrams, comparison tables, animated charts): `y: 185..1445` (fills ~66% of vertical frame cleanly; never leave `y: 1100..1450` empty—place live telemetry cards, contrast pills, or takeaway cards there)
  - Subtitles safe zone: `y: 1480..1790` (`bottom: 130px`, `height: 310px`), kept safely above Douyin/Reels bottom UI (`1810..1920`).

---

## 2. Theme Presets

### Preset A: `warm-storybook` (Kids / Elementary & Middle School / Parents / Psychology)
- **Voice**: `zh-CN-XiaoxiaoNeural`, `rate: "+8%"`
- **BGM Mood**: `warm-storybook` (104 BPM C-major kalimba + music-box sparkle)
- **Stage Background**: `radial-gradient(ellipse 100% 75% at 50% 34%, #FFFDF8 0%, #FFF5E4 55%, #FCEBD0 100%)`
- **Soft Card Surfaces**:
  - Main card: `#FFFFFF` with warm shadow (`#B4783C`, opacity `0.12`)
  - Positive / Growth / Mint: `#ECFDF5` / pill `#D1FAE5` / accent `#10B981`
  - Caution / Misconception / Peach-Coral: `#FFF1F2` / pill `#FFE4E6` / accent `#FB7185` / `#E11D48`
  - Highlight / Magic / Sunny Yellow: `#FFFBEB` / `#FEF3C7` / accent `#F59E0B`
  - Science / Info / Sky Blue: `#F0F9FF` / `#E0F2FE` / accent `#0284C7`
  - Experiment Header / Lavender: `#EDE9FE` / gradient `#C4B5FD → #7C3AED`
- **Subtitle Styling**:
  - Normal: Cream white (`#FFFFFF → #FFF6E5`) with warm chocolate stroke `#5C3D2E` (`stroke-width: 10`, `paint-order: stroke fill`)
  - Gold punchline (`style: "gold"`): 2-line stacked — top cream (`44px`), bottom sunny gold-orange (`#FEF08A → #FBBF24 → #EA580C`, `64px`) with `#4A2C1D` stroke (`stroke-width: 13`)

### Preset B: `minimal-editorial` (Logic / Cognitive Bias / Finance / Tech / Adults)
- **Voice**: `zh-CN-YunjianNeural` or `zh-CN-YunxiNeural`, `rate: "+12%"`
- **BGM Mood**: `mystery-logic` (112 BPM A-minor plucked marimba + clock pulse)
- **Stage Background**: `radial-gradient(ellipse 95% 70% at 50% 42%, #F7F8FA 0%, #ECEFF4 56%, #DFE4EC 100%)`
- **Soft Card Surfaces**:
  - Main card: `#FFFFFF` with slate shadow (`#0F172A`, opacity `0.09`)
  - Header bar: `#1E293B → #334155`
  - Alternating table tints: `#F1F5F9` / `#E8EDF5`
  - Semantic accents: Emerald `#10B981` (`#ECFDF5`), Crimson `#EF4444` (`#FEF2F2`), Gold `#EAB308` (`#FEF3C7`)
- **Subtitle Styling**:
  - Slightly italicized (`skewX(-6)`), white (`#FFFFFF → #EEF2F7`) / gold (`#FFF5B8 → #F7C942 → #D99018`) with `#1E293B` stroke (`paint-order: stroke fill`).

---

## 3. Top Multi-Chapter Live-Filling Progress Bar (Signature Pattern)

No brand title on top-left; all chapters sit side-by-side in one full-width pill container. As playback moves through a chapter, a clipped fill layer sweeps left-to-right across the chapter name, seamlessly flipping text from muted to crisp white.

```html
<style>
  #chapter-bar {
    position: absolute; top: 56px; left: 48px; right: 48px; height: 76px; z-index: 50;
    background: rgba(255, 255, 255, 0.90); border-radius: 26px; padding: 8px;
    display: flex; gap: 8px; box-shadow: 0 10px 26px rgba(15, 23, 42, 0.10);
  }
  .ch-tab { position: relative; flex: 1; height: 100%; border-radius: 20px; background: #FFF6E6; overflow: hidden; }
  .ch-layer {
    position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
    font-size: 25px; font-weight: 900; letter-spacing: 1.5px; white-space: nowrap;
  }
  .ch-base { color: #9A7B64; }
  .ch-fill {
    background: linear-gradient(90deg, #FBBF24 0%, #F59E0B 55%, #F97316 100%);
    color: #FFFFFF; clip-path: inset(0 100% 0 0);
  }
  .ch-tab.done .ch-fill { background: linear-gradient(90deg, #FCD34D 0%, #F59E0B 100%); }
</style>

<div id="chapter-bar"></div>
<script>
  // Dynamically build tabs from window.__TIMELINE__.chapters
  const bar = document.getElementById('chapter-bar');
  for (const ch of window.__TIMELINE__.chapters) {
    bar.innerHTML += `
      <div class="ch-tab" id="ch-tab-${ch.act}">
        <div class="ch-layer ch-base">${ch.label}</div>
        <div class="ch-layer ch-fill" id="ch-fill-${ch.act}">${ch.label}</div>
      </div>`;
  }
  function updateChapterBar(t) {
    for (const ch of window.__TIMELINE__.chapters) {
      const p = Math.max(0, Math.min(1, (t - ch.start) / Math.max(ch.end - ch.start, 0.001)));
      document.getElementById(`ch-fill-${ch.act}`).style.clipPath = `inset(0 ${((1 - p) * 100).toFixed(2)}% 0 0)`;
      document.getElementById(`ch-tab-${ch.act}`).classList.toggle('done', p >= 1);
    }
  }
</script>
```

---

## 4. `script.json` Schema (Input to `scripts/gen_voice.py`)

```json
{
  "title": "成长型思维：为什么别只夸孩子真聪明？",
  "theme": "warm-storybook",
  "bgm_mood": "warm-storybook",
  "voice": "zh-CN-XiaoxiaoNeural",
  "rate": "+8%",
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "chapters": {
    "1": "拼图实验",
    "2": "两句夸奖",
    "3": "惊人反转",
    "4": "大脑肌肉",
    "5": "魔法换句"
  },
  "lines": [
    {
      "id": 0,
      "act": 1,
      "pause": 0.25,
      "style": "normal",
      "sub1": "屏幕显示的短字幕",
      "sub2": "",
      "text": "实际念出来的完整口语旁白。",
      "sfx": [
        { "type": "bubble", "offset": 0.3, "gain": 0.16, "pan": 0.0 }
      ]
    },
    {
      "id": 1,
      "act": 1,
      "pause": 0.40,
      "style": "gold",
      "sub1": "引出金句的上半句",
      "sub2": "放大的金色核心金句！",
      "text": "引出金句的上半句，放大的金色核心金句！"
    }
  ]
}
```

## 5. Deterministic Animation Contract (`video.html`)

Every `video.html` MUST:
1. Load `<script src="timeline.js"></script>` (generated by `gen_voice.py`).
2. Expose `window.renderAt(t)` as a **pure deterministic function of timestamp `t` (seconds)**—never rely on `requestAnimationFrame` or CSS `animation`/`transition` clocks.
3. Wrap long single-line Chinese subtitles (>15 chars for 9:16 width) cleanly at punctuation marks (`，、：！？—`) so subtitles never clip off left/right margins.
4. Keep every SVG text badge/pill wide enough (`width >= charCount * fontSize + 64`) so text never touches pill edges.
