---
name: english-vocab-anki
description: "把英语输入（文章、字幕 .srt/.vtt、纯文本、演讲稿、已有词表 CSV）整理成精装 Anki 牌组 .apkg，可直接导入 AnkiDroid/Anki。默认挑选 CEFR B1 及以上难度的单词、短语和专业术语，每张卡包含：音标、AI 发音（单词 + 例句 mp3）、中文释义、原文例句、例句中文翻译、多义词的其他常见义，浅色/深色双主题（浅色 #F5F1E8 / 深色暖棕 #26211B）。用户说「做 Anki 卡片 / 背单词牌组 / 把这个视频或文章的词汇做成 anki / 生成 apkg」时使用。"
disable-model-invocation: true
allowed-tools:
  - Bash
  - Read
  - Write
  - Glob
  - Grep
---

# English Vocab → Anki 牌组

把英文材料变成一套「拿来就能背」的 AnkiDroid 牌组。核心思路：**Claude 负责选词和写卡片内容（中文释义、翻译、其他常见义），脚本负责音标、发音音频、排版和打包**。

脚本：`scripts/build_deck.py`（相对本 skill 目录）。依赖：`python -m pip install genanki eng_to_ipa edge-tts`（首次使用前检查，缺则装）。需要手机时用 `adb`。

## 1. 读取并清洗输入

输入可能是文件路径或直接粘贴的文本：

| 类型 | 处理 |
|---|---|
| `.srt` / `.vtt` | 去掉序号行、时间轴行（`00:00:01,000 --> ...`）、`WEBVTT` 头、`<i>/<font>` 等标签；合并连续重复行；按句子拼接 |
| `.txt` / `.md` / `.html` | 去 HTML 标签，保留正文段落 |
| 视频/音频文件（无字幕） | 先找同目录同名 `.srt/.vtt`；都没有就告诉用户需要先提供字幕或文字稿 |
| 已有词表 `.csv`（列 `Front,Back,Tags`） | 可直接交给脚本（`--cards xxx.csv`），但 `example_cn` / `other` 为空；建议先按第 3 节转成 `cards.json` 补全 |

## 2. 选词（默认：CEFR B1 及以上）

**包含**三类，`kind` 取值固定：

- `核心词`：承载意义的单词，**原形 + 词性后缀**：`stride (n.)`、`optimize (v.)`、`minimal (adj.)`、`unconsciously (adv.)`；无词性可不加。
- `短语`：原文里的固定搭配、动词短语、习语：`stay ahead of`、`break down (into)`、`one size fits all`。
- `专业术语`：领域名词/术语（可多词）：`gait cycle`、`plantar fasciitis`、`shin splints`。

**排除**：A1/A2 基础词（the、make、good、walk 这类）、人名地名专名、数字、纯功能词、对理解文章没帮助的词。判断拿不准时按主流词典 CEFR 估计，**宁可选 B1 起步也不要收 A2 基础词**。

**默认不包含** `句型` 和 `金句`；用户明确说「加上句型/金句/好句子」时才加（`句型` 如 `That said, …`，`金句` 为原文整句摘录，金句不生成音标）。

数量：自然提取，不硬凑。通常 3~5 分钟材料 15~40 条，10 分钟视频 40~80 条。同一词只收一次；出现多个义项时合并到一条，`meaning` 用「；」并列。

**出处句优先**：每个入选词条写卡前，先在清洗后的输入字幕/英文原文中检索该词（或其词形变化）实际出现的句子，作为 `example` 的来源（见第 3 节）。

## 3. 写 `cards.json`

写到临时工作目录（如 `%TEMP%\vocab-anki-build\cards.json`），UTF-8，数组，每条：

```json
{
  "word": "cover (v.)",
  "level": "B1",
  "kind": "核心词",
  "meaning": "走完，跑完（一段距离）",
  "example": "to cover 800 kilometers",
  "example_cn": "走完 800 公里",
  "other": "覆盖；遮盖；包括，涉及；报道；足以支付"
}
```

字段要求：

- `level`：`B1` / `B2` / `C1` / `C2`。
- `meaning`：简洁中文，**贴合原文语境**（不是词典第一条）。多义并列用「；」。
- `example`：**必须优先从输入的字幕或英文文章中选取原句**——找到该词（含词形变化，如 `flock (v.)` → `crowds flocked to Chicago`）在原文中实际出现的句子，截取包含它的自然短句/从句（≤ 约 15 词，保持语法完整，尽量不改写原文用词）；**只有原文里确实找不到该词的合适句子时**，才自写一个简短自然的例句。禁止在原文有现成句子时用词典例句或自造句。
- `example_cn`：例句的**自然中文翻译**，由你逐条翻译，不要机翻；专业术语全文统一（如 支撑相、摆动相、胫骨应力综合征、足底筋膜炎、划圈步态）。
- `other`：**只给多义词**补 2~4 个高频其他义项，带词性（`n. 羊群；鸟群`、`(v.) 拉紧，扭伤`），不重复语境义，**不要列全部义项**。单义词、纯专业术语留 `""`。短语可写词根的其他义：`sweep: 清扫；席卷；掠过`。
- 专业词 cmudict 可能没有，音标脚本会保留原词；常见可先手工记在脚本 `MANUAL_IPA` 或运行时看输出后补。

## 4. 生成 apkg

```powershell
python -I -X utf8 "<本 skill 目录>\scripts\build_deck.py" `
  --cards "<cards.json>" `
  --deck "<牌组名，如 主题名 Vocab>" `
  --out "<输出路径，ASCII 文件名>.apkg" `
  --voice en-US-AriaNeural `
  --push
```

参数：

- `--voice`：默认 `en-US-AriaNeural`（美音女声）；英音 `en-GB-SoniaNeural`；男声 `en-US-GuyNeural`。
- `--no-audio`：离线/不想生成发音时用，卡片只留音标和文字。
- `--push`：检测到 adb 设备时自动推到 `/sdcard/Download/`；`--push-name` 可改手机上的 ASCII 文件名。
- 输出文件默认放源文件同目录或 `Downloads`，文件名用 ASCII（中文名 adb 会截断）。

脚本自动完成：清洗单词 → IPA 音标（eng_to_ipa + `MANUAL_IPA` 手补）→ edge-tts 生成单词/例句 mp3（按文本 hash 缓存到 `%TEMP%\vocab-anki-build\media`，跨牌组复用）→ genanki 打包。构建后确认输出里有 `OK: N notes, M media`。

## 5. 卡片设计（已定稿，v5）

- 字段：`Word, IPA, Level, Meaning, Example, ExampleCN, Other, Kind, Layout, WordAudio, ExampleAudio`
- 正面：等级 + 类型胶囊标签 → 衬线大字单词（42px；短语 28px；整句 22px 左对齐）→ 音标 `/…/` → 音频（自动朗读单词）。**没有** "tap to reveal" 文字。
- 背面：小号单词 + 小号音标 → 彩色短横线 → 左对齐中文释义 → 「其他常见义」胶囊标签 + 灰字 → 例句框（英文斜体 + 中文翻译 + 音频自动朗读例句）。
- 配色：浅色背景 `#F5F1E8`、面板 `#FFFDF8`、边框 `#E7E0D2`；深色「暖棕夜读」背景 `#26211B`、面板 `#302A22`、边框 `#423A2F`、正文 `#EFE7DA`、次要 `#A79B89`。
- 等级色：B1 青、B2 靛、C1 玫红、C2 紫（深色模式有对应的亮色版）。
- 改样式改脚本里的 `CSS` / `QFMT` / `AFMT` 即可，改字段时记得递增 model id（当前 `1709443301`）。

## 6. 推送到手机并收尾

`--push` 成功会打印手机上的路径与文件大小。然后告诉用户：

1. 在 AnkiDroid 里**先删掉旧的同名牌组**（避免重复）；
2. 用文件管理器点开 `Download/<name>.apkg`（或 AnkiDroid ⋮ → 导入），确认条数；
3. 若被「Select language / Don't speak」弹窗打扰：那是旧版自动 TTS，设置 → Advanced → 取消勾选 Text to Speech；
4. 若没声音：AnkiDroid 设置 → Review 里确认自动播放音频开启。

最后用中文简报：多少条、多少音频、哪些类型、哪些词补了其他常见义、音标特例、输出路径/手机路径。

## 常见坑

1. CSV 带 BOM → 用 `utf-8-sig` 读。
2. Windows 控制台输出 IPA 会 GBK 报错 → 用 `python -I -X utf8` 并设 `[Console]::OutputEncoding=[Text.Encoding]::UTF8`。
3. adb 推送文件名用 ASCII；`adb shell ls` 含空格路径要加引号。
4. edge-tts 需要联网；失败会自动跳过该条音频并在最后 warning，不阻塞打包。
5. 不要用 Anki 模板 `{{tts}}` 或系统 TTS：目标手机只有 OPPO 引擎，发音差。
6. 不要用 `color-mix()` 之类新 CSS，直接用预定义的 `--accent-soft` 纯色。
