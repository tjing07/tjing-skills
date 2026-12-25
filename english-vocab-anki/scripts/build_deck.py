# -*- coding: utf-8 -*-
"""Build a styled, audio-enabled Anki .apkg from cards.json (or legacy CSV).

Usage:
  python -I -X utf8 build_deck.py --cards cards.json --deck "Deck Name" --out deck.apkg [--push]

cards.json: list of objects:
  {"word","level","kind","meaning","example","example_cn","other"}
"""
import argparse, asyncio, csv, hashlib, json, os, re, subprocess, sys, tempfile, zlib

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    import genanki
    import eng_to_ipa as ipa_lib
except ImportError as e:
    sys.exit(f"缺少依赖: {e}. 请先运行: python -m pip install genanki eng_to_ipa edge-tts")

MANUAL_IPA = {
    "midstance": "ˈmɪdˌstæns", "midswing": "ˈmɪdˌswɪŋ", "pre-swing": "ˈpriˌswɪŋ",
    "push-off": "ˈpʊʃˌɔf", "circumduction": "ˌsɜrkəmˈdʌkʃən", "plantar": "ˈplæntər",
    "fascia": "ˈfæʃiə", "fasciitis": "ˌfæʃiˈaɪtɪs", "pedestrianism": "pəˈdɛstriənɪzəm",
    "racewalking": "ˈreɪsˌwɔkɪŋ",
}
POS_RE = re.compile(r"\([A-Za-z]+\.\)")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def clean_for_speech(word: str) -> str:
    s = POS_RE.sub("", word)
    s = re.sub(r"\+\s*[\u4e00-\u9fff]+", "", s)
    s = s.replace("(", " ").replace(")", " ")
    s = re.sub(r"[…\.]{2,}", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or word


def make_ipa(word: str) -> str:
    s = re.sub(r"\+\s*[\u4e00-\u9fff]+", "", word)
    if CJK_RE.search(s):
        return ""
    s = POS_RE.sub("", s)
    s = re.sub(r"\([^)]*\)", "", s)
    s = re.sub(r"…+\s*$", "", s).strip().rstrip(",; ")
    toks = re.findall(r"[A-Za-z][A-Za-z'\-]*|/", s)
    out = []
    for t in toks:
        if t == "/":
            out.append("·")
            continue
        low = t.lower()
        if low in MANUAL_IPA:
            out.append(MANUAL_IPA[low]); continue
        try:
            got = ipa_lib.convert(low)
        except Exception:
            got = ""
        out.append(got.replace("*", "") if got and "*" not in got and got != low else low)
    return re.sub(r"\s+", " ", " ".join(out)).strip()


def layout_of(kind: str, word: str) -> str:
    if kind == "金句":
        return "sentence"
    if kind in ("短语", "句型") or len(re.findall(r"[A-Za-z][A-Za-z'\-]*", word)) > 2:
        return "phrase"
    return "word"


# ---------------------------------------------------------------- input ----
def parse_legacy_back(back: str):
    back = (back or "").strip()
    m = re.match(r"^([ABC][12])\s*·\s*(.*)$", back, re.S)
    level, rest = (m.group(1), m.group(2)) if m else ("", back)
    parts = re.split(r"<br\s*/?>", rest, maxsplit=1)
    meaning = re.sub(r"<[^>]+>", "", parts[0]).strip()
    example = re.sub(r"<[^>]+>", "", parts[1]).strip() if len(parts) > 1 else ""
    return level, meaning, example


def load_cards(path: str):
    ext = os.path.splitext(path)[1].lower()
    cards = []
    if ext == ".json":
        raw = json.load(open(path, encoding="utf-8-sig"))
        for it in raw:
            cards.append({k: str(it.get(k, "") or "").strip() for k in
                          ("word", "level", "kind", "meaning", "example", "example_cn", "other")})
    else:
        rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
        for r in rows:
            tags = (r.get("Tags") or "").split()
            kind = tags[0] if tags else "核心词"
            level, meaning, example = parse_legacy_back(r.get("Back", ""))
            level = level or next((t for t in tags if re.fullmatch(r"[ABC][12]", t)), "B2")
            cards.append({
                "word": (r.get("Front") or "").strip(), "level": level, "kind": kind,
                "meaning": meaning, "example": example,
                "example_cn": (r.get("ExampleCN") or "").strip(),
                "other": (r.get("Other") or "").strip(),
            })
    seen, out = set(), []
    for c in cards:
        if not c["word"]:
            continue
        key = c["word"].lower()
        if key in seen:
            print(f"[warn] duplicate skipped: {c['word']}")
            continue
        seen.add(key)
        if not re.fullmatch(r"[ABC][12]", c["level"]):
            print(f"[warn] bad level {c['level']!r} for {c['word']} -> B2")
            c["level"] = "B2"
        c["kind"] = c["kind"] or "核心词"
        out.append(c)
    return out


# ---------------------------------------------------------------- audio ----
async def gen_audio(jobs, media_dir, voice):
    """jobs: list of (filename, text). Returns failed list."""
    import edge_tts
    sem = asyncio.Semaphore(6)
    failed = []
    abort = {"n": 0}

    async def one(name, text):
        path = os.path.join(media_dir, name)
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            return
        if abort["n"] > 10:
            failed.append((name, text)); return
        async with sem:
            for attempt in range(3):
                try:
                    await edge_tts.Communicate(text, voice).save(path)
                    if os.path.getsize(path) > 1000:
                        return
                except Exception:
                    abort["n"] += 1
                    await asyncio.sleep(1.5 * (attempt + 1))
            failed.append((name, text))

    await asyncio.gather(*(one(n, t) for n, t in jobs))
    return failed


def audio_name(prefix, text):
    h = hashlib.md5((prefix + "::" + text).encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{h}.mp3"


# ------------------------------------------------------------------ css ----
CSS = r"""
.card {
  --bg: #f5f1e8;
  --fg: #1b2130;
  --muted: #5f6878;
  --panel: #fffdf8;
  --border: #e7e0d2;
  --accent: #6366f1;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
  font-size: 18px;
  color: var(--fg);
  background: var(--bg);
  text-align: center;
  padding: 28px 20px 36px;
  margin: 0;
  -webkit-font-smoothing: antialiased;
}
.card.nightMode, .nightMode .card {
  --bg: #26211b;
  --fg: #efe7da;
  --muted: #a79b89;
  --panel: #302a22;
  --border: #423a2f;
}
.stage { max-width: 620px; margin: 0 auto; }
.stage.lv-B1 { --accent: #0d9488; --accent-soft: #d7f3ef; }
.stage.lv-B2 { --accent: #4f46e5; --accent-soft: #e0e1fb; }
.stage.lv-C1 { --accent: #e11d48; --accent-soft: #fbdde4; }
.stage.lv-C2 { --accent: #7c3aed; --accent-soft: #e9defc; }
.nightMode .stage.lv-B1 { --accent: #5eead4; --accent-soft: #1f3632; }
.nightMode .stage.lv-B2 { --accent: #b4b8fc; --accent-soft: #30314f; }
.nightMode .stage.lv-C1 { --accent: #fda4af; --accent-soft: #43262d; }
.nightMode .stage.lv-C2 { --accent: #c4b5fd; --accent-soft: #33274d; }

@keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
.stage { animation: rise .26s ease-out both; }

.meta { display: flex; gap: 8px; justify-content: center; align-items: center; margin-bottom: 24px; }
.pill { font-size: 12px; font-weight: 700; letter-spacing: .09em; padding: 5px 11px; border-radius: 999px; line-height: 1; }
.pill.level { background: var(--accent-soft); color: var(--accent); }
.pill.kind { color: var(--muted); border: 1px solid var(--border); font-weight: 600; }

.word {
  font-family: Georgia, "Times New Roman", "Noto Serif SC", serif;
  font-size: 42px;
  font-weight: 700;
  letter-spacing: -0.015em;
  line-height: 1.18;
  overflow-wrap: anywhere;
}
.stage.phrase .word { font-size: 28px; line-height: 1.4; }
.stage.sentence .word { font-size: 22px; line-height: 1.55; font-weight: 600; text-align: left; }
.stage .word.small { font-size: 28px; opacity: .92; }
.stage.phrase .word.small { font-size: 22px; }
.stage.sentence .word.small { font-size: 18px; }

.ipa {
  margin-top: 10px;
  font-family: "Segoe UI", "Noto Sans", "Lucida Sans Unicode", "Arial Unicode MS", sans-serif;
  font-size: 19px;
  font-weight: 400;
  color: var(--muted);
  letter-spacing: .015em;
  line-height: 1.45;
  overflow-wrap: anywhere;
}
.stage.phrase .ipa { font-size: 16px; }
.stage .ipa.small { font-size: 15px; margin-top: 6px; }

.rule { width: 40px; height: 3px; border-radius: 2px; background: var(--accent); margin: 22px auto 20px; opacity: .9; }

.meaning { font-size: 22px; font-weight: 600; line-height: 1.55; text-align: left; }
.stage.sentence .meaning { font-size: 19px; }
.example {
  margin-top: 20px;
  padding: 14px 18px;
  background: var(--panel);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: 12px;
  font-size: 17px;
  color: var(--muted);
  text-align: left;
  line-height: 1.55;
}
.ex-en { font-style: italic; }
.other { margin-top: 14px; text-align: left; font-size: 15px; color: var(--muted); line-height: 1.55; }
.other .lbl {
  display: inline-block; font-size: 11px; font-weight: 700; letter-spacing: .08em;
  color: var(--accent); border: 1px solid var(--border); border-radius: 999px;
  padding: 2px 8px; margin-right: 6px; vertical-align: 1px;
}
.ex-cn { margin-top: 8px; font-style: normal; font-size: 15px; color: var(--fg); opacity: .78; line-height: 1.5; }
.audio { margin-top: 18px; font-size: 14px; color: var(--muted); }
.audio a, .audio .replay-button { opacity: .75; }
"""

QFMT = """<div class="stage {{Layout}} lv-{{Level}}">
  <div class="meta">
    <span class="pill level">{{Level}}</span>
    <span class="pill kind">{{Kind}}</span>
  </div>
  <div class="word">{{Word}}</div>
  {{#IPA}}<div class="ipa">/{{IPA}}/</div>{{/IPA}}
  <div class="audio">{{WordAudio}}</div>
</div>"""

AFMT = """<div class="stage {{Layout}} lv-{{Level}}">
  <div class="meta">
    <span class="pill level">{{Level}}</span>
    <span class="pill kind">{{Kind}}</span>
  </div>
  <div class="word small">{{Word}}</div>
  {{#IPA}}<div class="ipa small">/{{IPA}}/</div>{{/IPA}}
  <div class="rule"></div>
  <div class="meaning">{{Meaning}}</div>
  {{#Other}}<div class="other"><span class="lbl">其他常见义</span>{{Other}}</div>{{/Other}}
  {{#Example}}<div class="example"><div class="ex-en">{{Example}}</div>{{#ExampleCN}}<div class="ex-cn">{{ExampleCN}}</div>{{/ExampleCN}}{{#ExampleAudio}}<div class="audio">{{ExampleAudio}}</div>{{/ExampleAudio}}</div>{{/Example}}
</div>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", required=True)
    ap.add_argument("--deck", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="en-US-AriaNeural")
    ap.add_argument("--workdir", default=os.path.join(tempfile.gettempdir(), "vocab-anki-build"))
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--push-name", default="")
    args = ap.parse_args()

    cards = load_cards(args.cards)
    if not cards:
        sys.exit("没有可用的卡片")
    media_dir = os.path.join(args.workdir, "media")
    os.makedirs(media_dir, exist_ok=True)

    jobs, plan = [], []
    for c in cards:
        w_text = clean_for_speech(c["word"])
        e_text = c["example"].strip()
        w_name = audio_name("w", w_text)
        e_name = audio_name("e", e_text) if e_text else ""
        plan.append((w_name, e_name))
        jobs.append((w_name, w_text))
        if e_text:
            jobs.append((e_name, e_text))

    failed = []
    if not args.no_audio:
        try:
            failed = asyncio.run(gen_audio(jobs, media_dir, args.voice))
        except ImportError:
            print("[warn] edge_tts 未安装，跳过音频。pip install edge-tts")
        if failed:
            print(f"[warn] {len(failed)} audio files failed (cards will have no audio for those)")

    model = genanki.Model(
        1709443301,
        "Vocab Card (IPA+Audio+CN+Sepia)",
        fields=[{"name": n} for n in
                ("Word", "IPA", "Level", "Meaning", "Example", "ExampleCN", "Other", "Kind", "Layout", "WordAudio", "ExampleAudio")],
        templates=[{"name": "Recognition", "qfmt": QFMT, "afmt": AFMT}],
        css=CSS,
    )
    deck_id = abs(zlib.crc32(args.deck.encode("utf-8"))) % 900_000_000 + 1_000_000_000
    deck = genanki.Deck(deck_id, args.deck)
    media_files, seen_media = [], set()

    def add_media(name):
        p = os.path.join(media_dir, name)
        if name and os.path.exists(p) and os.path.getsize(p) > 1000 and p not in seen_media:
            seen_media.add(p); media_files.append(p)
            return True
        return False

    for c, (w_name, e_name) in zip(cards, plan):
        ipa = "" if c["kind"] == "金句" else make_ipa(c["word"])
        w_field = f"[sound:{w_name}]" if add_media(w_name) else ""
        e_field = f"[sound:{e_name}]" if add_media(e_name) else ""
        deck.add_note(genanki.Note(
            model=model,
            fields=[c["word"], ipa, c["level"], c["meaning"], c["example"], c["example_cn"],
                    c["other"], c["kind"], layout_of(c["kind"], c["word"]), w_field, e_field],
            tags=[c["kind"], c["level"]],
            guid=genanki.guid_for(args.deck + "::" + c["word"]),
        ))

    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    genanki.Package(deck, media_files=media_files).write_to_file(args.out)
    print(f"OK: {len(cards)} notes, {len(media_files)} media -> {args.out} ({os.path.getsize(args.out)} bytes)")
    kinds = {}
    for c in cards:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    print("kinds:", ", ".join(f"{k}={v}" for k, v in kinds.items()))
    print("with IPA:", sum(1 for c in cards if c["kind"] != "金句" and make_ipa(c["word"])))
    print("with other senses:", sum(1 for c in cards if c["other"]))

    if args.push:
        r = subprocess.run(["adb", "devices"], capture_output=True, text=True)
        if "\tdevice" not in r.stdout:
            print("[warn] no adb device connected; skipped push")
            return
        name = args.push_name or os.path.basename(args.out)
        if not re.fullmatch(r"[\x20-\x7e]+", name):
            name = "vocab-deck.apkg"
        remote = f"/sdcard/Download/{name}"
        r = subprocess.run(["adb", "push", args.out, remote], capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr.strip())
        r = subprocess.run(["adb", "shell", f"ls -l {remote}"], capture_output=True, text=True)
        print("phone:", r.stdout.strip())


if __name__ == "__main__":
    main()
