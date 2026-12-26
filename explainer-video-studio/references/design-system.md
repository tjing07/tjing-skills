# Explainer Video Visual Design System & Templates

## 1. Core Layout Rules (Default: 9:16 Vertical `1080 × 1920`)

- **No heavy black cartoon borders** on cards, tables, pills, or containers. Differentiate panels, rows, and table cells using **soft tonal background colors + subtle elevation shadows** (`feDropShadow` with low opacity `0.09–0.13`).
- **No bottom timeline bar, no bottom-right avatar/ghost**, unless the user explicitly asks for one.
- **Full-height vertical balance (avoid large empty bottom gaps!)**:
  - Top chapter progress bar: `y: 60..132` (`height: 72px`, `left/right: 44px`)
  - Hero visual stage (cards, diagrams, comparison tables, animated charts, AI illustrations): `y: 185..1445` (fills ~66% of vertical frame cleanly; never leave `y: 1100..1450` empty—place live telemetry cards, contrast pills, or takeaway cards there)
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
- **AI Illustration Style Lock** (see §6): `3D 黏土/软胶卡通渲染，柔和暖光棚拍，奶油暖色调，高细节，纯白背景`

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
- **AI Illustration Style Lock**: `极简 3D 渲染，哑光材质，冷灰蓝色调，柔和全局光照，纯白背景`

---

## 3. Top Multi-Chapter Live-Filling Progress Bar (Signature Pattern, v2)

Design rules (v2 — **no white outer frame, no fat gaps**):

- The bar has **no container**: no white pill background, no border, no padding, no outer shadow. It floats directly on the stage background.
- Chapters sit side-by-side separated only by a **small gap (`10px`)** — enough to read as separate segments, never as empty holes.
- Each segment is a self-contained soft pill (`border-radius: 22px`) with a translucent surface so the stage gradient shows through.
- **Upcoming**: translucent surface, muted label.
- **Active**: gradient fill sweeping left→right in real time, white label, soft colored glow, plus a bright leading edge on the fill boundary.
- **Done**: calmer, lighter gradient (no glow).
- No brand title on top-left; no bottom progress bar.

```html
<style>
  #chapter-bar {
    position: absolute; top: 60px; left: 44px; right: 44px; height: 72px; z-index: 50;
    background: transparent; padding: 0; display: flex; gap: 10px;   /* ← no white frame, tiny gap */
  }
  .ch-tab {
    position: relative; flex: 1; height: 100%; border-radius: 22px; overflow: hidden;
    background: rgba(255, 255, 255, 0.55);
    box-shadow: inset 0 0 0 1.5px rgba(180, 120, 60, 0.10), 0 6px 16px rgba(180, 120, 60, 0.08);
  }
  .ch-layer {
    position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
    font-size: 26px; font-weight: 800; letter-spacing: 2px; white-space: nowrap;
  }
  .ch-base { color: #A8907C; }
  .ch-fill {
    background: linear-gradient(100deg, #FDBA74 0%, #FB923C 45%, #F97316 100%);
    color: #FFFFFF; clip-path: inset(0 100% 0 0);
    text-shadow: 0 2px 6px rgba(154, 52, 18, 0.35);
  }
  .ch-fill::after {                      /* bright leading edge at the fill boundary */
    content: ''; position: absolute; right: 0; top: 0; bottom: 0; width: 6px;
    background: rgba(255, 255, 255, 0.6); filter: blur(2px);
  }
  .ch-tab.done .ch-fill { background: linear-gradient(100deg, #FCD34D 0%, #F59E0B 100%); }
  .ch-tab.done .ch-fill::after { display: none; }
  .ch-tab.active {
    box-shadow: 0 10px 24px rgba(249, 115, 22, 0.28), inset 0 0 0 1.5px rgba(249, 115, 22, 0.28);
  }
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
      const tab = document.getElementById(`ch-tab-${ch.act}`);
      tab.classList.toggle('done', p >= 1);
      tab.classList.toggle('active', p > 0 && p < 1);
    }
  }
</script>
```

`minimal-editorial` variant: `.ch-tab { background: rgba(255,255,255,0.62); box-shadow: inset 0 0 0 1.5px rgba(15,23,42,0.08), 0 6px 16px rgba(15,23,42,0.06); }`, `.ch-base { color: #94A3B8; }`, `.ch-fill { background: linear-gradient(100deg, #64748B 0%, #334155 55%, #0F172A 100%); }`, `.ch-tab.done .ch-fill { background: linear-gradient(100deg, #94A3B8 0%, #475569 100%); }`, `.ch-tab.active { box-shadow: 0 10px 24px rgba(15,23,42,0.22), inset 0 0 0 1.5px rgba(15,23,42,0.18); }`.

**Never** re-introduce a white rounded container around the tabs, and never use gaps larger than `12px`.

**Joined variant (this user's preference)**: `gap: 0`; inner edges square, only the outer ends rounded (`.ch-tab:first-child { border-radius: 22px 0 0 22px }`, `.ch-tab:last-child { border-radius: 0 22px 22px 0 }`); a 2px translucent divider inside each segment's right edge (`.ch-tab:not(:last-child)::after`); done segments use a **vertical** gradient so a joined bar does not band. Keep the active sweep, its bright leading edge and the glow.

---

## 4. Visual Asset Split: AI Images vs. SVG (Mandatory)

| Content type | Use | Why |
| --- | --- | --- |
| People: children, parents, teachers, faces, hands | **AI image (doubao CLI)** | SVG humans look cheap |
| Animals, food, toys, rooms, everyday scenes | **AI image** | Rich texture, instantly readable |
| Emotion close-ups, character mascots | **AI image** | Expressive faces matter |
| Charts, bars, timelines, flow diagrams, arrows | **SVG** | Needs exact numbers & animation |
| Text, labels, pills, badges, numbers, formulas | **SVG** | Crisp typography |
| Icons, geometric decorations, blobs, progress, checkmarks | **SVG** | Lightweight & animatable |
| Abstract concepts (brain, neuron, puzzle) | **SVG** (stylized) or AI image, per scene | Pick whichever reads clearer |

**Rule of thumb: if a human eye would judge it as "a drawing of a person", it must be an AI image, not SVG shapes.**

### 4.1 Embedding AI Images in `video.html`

- Generate with a **pure white background (`#FFFFFF`)**; `gen_assets.py` then converts every asset to a **real transparent PNG** (border-connected white flood fill). Transparent PNG is the default and what you should rely on:

```css
.ai-asset {
  position: absolute;                 /* or SVG <image> inside the stage */
  filter: drop-shadow(0 18px 28px rgba(180, 120, 60, 0.22));   /* real alpha → real shadow */
  transform-origin: 50% 100%;         /* animate from the feet for characters */
  will-change: transform, opacity;
}
```

- Inside the SVG stage use `<image href="assets/child_surprised.png" x="…" y="…" width="…" height="…" preserveAspectRatio="xMidYMid meet"/>`.
- Never stretch: keep the native aspect ratio (`meet` / `object-fit: contain`).
- Rounded "portrait card" framing is allowed via `clip-path` / `border-radius` + `overflow: hidden` on a wrapper — but do **not** put a border stroke around it.
- **Assets that touch the image border are cropped there** (半身像, scenes with a table or floor): never float them raw with a drop shadow — the cut edge shows. Put them in a circular or rounded `clipPath` frame with a tinted background, or anchor the cut edge to a card edge. The frame is not a border: no outline around it.
- **Fallback when an asset could not be cut out** (still white background): use `mix-blend-mode: multiply` and **no `filter` on that same element** — Chrome disables blending as soon as a `filter` is applied to the element, which leaves a visible white box. Fake the shadow with a separate blurred ellipse `<div>` underneath instead.
- If a cutout ate into the subject (e.g. a white shirt), re-run with a lower tolerance: `python "<SKILL_DIR>/scripts/gen_assets.py" --project <dir> --only <id> --force --cutout-tolerance 12`.
- **Preload contract**: create every `<img>` / `<image>` at load time (not lazily inside `renderAt`) and expose:

```js
window.__READY__ = Promise.all(
  [...document.images].map(img => (img.decode ? img.decode().catch(() => {}) : Promise.resolve()))
);
```

`render_video.mjs` awaits `window.__READY__` before the first frame, so images are guaranteed decoded.

### 4.2 Animating AI Images

- Only `transform` (translate / scale / rotate) and `opacity` — driven by `renderAt(t)` with easing helpers.
- Typical entrances: `scale(0.82→1) + translateY(40→0) + opacity(0→1)` over `0.45s`, with a slight overshoot (`easeOutBack`).
- Idle life: gentle float (`translateY(sin(t*2)*6)`) and tiny rotation — cheap "breathing" that makes stills feel alive.
- Always keep the character's feet/anchor point fixed when scaling (`transform-origin: 50% 100%`).

---

## 5. `script.json` Schema (Input to `scripts/gen_voice.py`)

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

## 6. `assets.json` Schema (Input to `scripts/gen_assets.py`)

```json
{
  "style": "3D 黏土卡通渲染，柔和暖光棚拍，奶油暖色调，高细节，纯白背景，无文字无水印",
  "size": "1024x1024",
  "assets": [
    { "id": "child_surprised", "prompt": "一个6岁的小男孩，惊讶表情，嘴巴微张，双手捂脸，半身像" },
    { "id": "mom_smile", "prompt": "一位年轻的妈妈，温柔微笑，蹲下与孩子平视，半身像" },
    { "id": "puzzle_pieces", "prompt": "几块彩色的拼图散落在桌面上，俯视视角" }
  ]
}
```

- `id` doubles as the filename (`assets/<id>.png`) and the key in `window.__ASSETS__`.
- Optional per-asset overrides: `"size"`, `"style"`, `"out"`.
- Keep a **consistent style string** across the whole project — it is appended to every prompt, which is what keeps characters visually coherent.
- Budget: 4–8 assets per 60–90s video. Generation is slow (measured ≈5–8 min each; run with `--jobs 3`).
- Avoid pure-white or light-grey garments for characters: the automatic cutout removes light, low-chroma areas that touch the image border, so a white shirt can be eaten. Ask for coloured clothing instead.

## 7. Deterministic Animation Contract (`video.html`)

Every `video.html` MUST:
1. Load `<script src="timeline.js"></script>` (generated by `gen_voice.py`) and, when AI assets are used, `<script src="assets.js"></script>` (generated by `gen_assets.py`).
2. Expose `window.renderAt(t)` as a **pure deterministic function of timestamp `t` (seconds)**—never rely on `requestAnimationFrame` or CSS `animation`/`transition` clocks.
3. Expose `window.__READY__` (see §4.1) when images are present.
4. Wrap long single-line Chinese subtitles (>15 chars for 9:16 width) cleanly at punctuation marks (`，、：！？—`) so subtitles never clip off left/right margins.
5. Keep every SVG text badge/pill wide enough (`width >= charCount * fontSize + 64`) so text never touches pill edges.
6. A group that carries a **positioning** transform (a card placed at x,y, a translated panel) must have its children animated in the group's **local** coordinates (0,0 = group origin) — absolute stage coordinates double-apply the parent transform and throw the element off-canvas. A container whose only transform is a transient entrance offset (e.g. a chapter root that fades/rises in) may keep absolute children: the offset simply adds to the entrance.

## 8. Visual QA Checklist (run before full render)

- Chapter bar: no white outer frame, gaps ≤ 12px, labels centered, active segment glows, done segments calmer.
- AI assets: transparent (no white box edges), subject not cropped at the frame edge, shadow falls on the subject only, consistent style across assets, no text/watermark baked into the image.
- No SVG stick-figure people left in the scene.
- Every AI image is inside the frame at the moment its beat fires (watch for a parent group translating it twice).
- Text never touches pill/card edges; nothing overlaps the subtitle zone (`y: 1480..1790`).
- No large dead vertical whitespace between `y: 185..1445`.

---

## 9. 3:4 封面设计规则 (`cover.html`)

- **尺寸**：默认 `1242 × 1656`（严格 3:4，小红书 / 抖音通用）；其他 3:4 尺寸用 `render_cover.mjs --width … --height …`。
- **信息量上限**：主标题（≤ 2 行）+ 1–2 张主视觉 + 每张图 ≤ 1 个短标签（≤ 4 字）。不放章节条、进度条、字幕区、说明性横幅、平台角标——封面在缩略图里只有一秒注意力。
- **标题**：第一行白→奶油渐变 + 巧克力描边（`#5C3D2E`），第二行金色渐变（`#FEF08A → #FBBF24 → #EA580C`）+ 深棕描边（`#4A2C1D`）；字号 140–190px，`stroke-width` 20–24，`paint-order: stroke fill`，加 `feDropShadow` 投影；每行 ≤ 5 个字，缩到 1/4 尺寸仍可读。
- **主视觉**：复用 `assets.js` 里已生成的透明插画，不为封面新生成。半身像用圆形或圆角 `clipPath` 框承载（否则会露出裁切边），两张对比图可各旋转 ±3° 做成拼贴；标签用圆角 pill 压在框的上/下边缘。
- **留白**：四周 ≥ 60px、底部 ≥ 120px，主体占画面 65%–80%。
- **一致性**：配色、字体、插画风格与视频同主题预设。
- **渲染与检查**：`node scripts/render_cover.mjs --project <dir>` → 用 `read` 看图 → 交付。
- **参考示例**：`references/cover-example.html`（改文案、尺寸与 `assets.js` 里的插画 id 即可复用）。

---

## 10. 语音倍速版本约定 (`SPEED` / `K`)

`video.html` 顶部必须声明：

```js
const SPEED = 1.0;      // 基线；make_speed_variant.py 会写入实际倍速
const K = 1 / SPEED;    // 说话节奏偏移乘 K
```

- **必须乘 `K` 的偏移**（跟着某个词出现的动作）：气泡弹出、选项高亮/打勾、头像切换、曲线生长、换句/划线、条形图推进、结论卡等——写作 `line.start + X * K`。
- **不乘 `K` 的偏移**（结构性入场）：标题、卡片底板、背景装饰、顶部章节条、字幕淡入。
- **保持不变**：动画时长（0.45s 弹出等）、句间停顿、BGM 速度；`script.json` 里的 `sfx.offset` 由脚本按 `1/speed` 缩放。
- **流程**：`make_speed_variant.py --speed 1.2` → `--preview` 检查同步点 → 渲染 `<name>_1.2x.mp4`；1.0x 基线保存在 `backup_1x/`。
- **建议范围**：1.1–1.3；超过 1.4 改用更高的 edge-tts `rate` 重新合成，而不是继续拉伸。
