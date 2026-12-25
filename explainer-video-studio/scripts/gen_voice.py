#!/usr/bin/env python3
"""
Step 1: Synthesize Chinese/multilingual voiceover via edge-tts, trim silence,
measure exact millisecond durations via ffprobe, and emit voice.wav + timeline.json + timeline.js.

Usage:
  python gen_voice.py --project <project_dir> [--script script.json]
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import edge_tts


def probe_duration(path: str) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        text=True,
    ).strip()
    return float(out)


async def synth_clips(lines, clips_dir, voice, rate):
    os.makedirs(clips_dir, exist_ok=True)
    for idx, item in enumerate(lines):
        lid = item.get("id", idx)
        item["id"] = lid
        mp3 = os.path.join(clips_dir, f"line_{lid:02d}.mp3")
        wav = os.path.join(clips_dir, f"line_{lid:02d}.wav")

        if not (os.path.exists(wav) and os.path.getsize(wav) > 2000):
            for attempt in range(5):
                try:
                    comm = edge_tts.Communicate(item["text"], voice, rate=rate)
                    await asyncio.wait_for(comm.save(mp3), timeout=15.0)
                    if os.path.exists(mp3) and os.path.getsize(mp3) > 500:
                        break
                except Exception as exc:
                    if attempt == 4:
                        raise RuntimeError(f"edge-tts failed on line {lid}: {exc}") from exc
                    await asyncio.sleep(1.2 * (attempt + 1))

            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", mp3,
                    "-af",
                    "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,"
                    "areverse,"
                    "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB,"
                    "areverse",
                    "-ar", "44100", "-ac", "1", wav,
                ],
                check=True,
            )
            await asyncio.sleep(0.2)

        item["wav"] = wav
        item["dur"] = probe_duration(wav)
        print(f"  [{lid:02d}] {item['dur']:.2f}s | {item.get('sub1', '')} {item.get('sub2', '')}", flush=True)


def build_voice_and_timeline(project_dir: str, cfg: dict):
    lines = cfg["lines"]
    cursor = float(cfg.get("lead_in", 0.35))
    tail_pad = float(cfg.get("tail_pad", 0.50))
    timeline = []
    filter_parts = []
    inputs = []

    for idx, item in enumerate(lines):
        start = round(cursor, 3)
        end = round(cursor + item["dur"], 3)
        entry = {
            "id": item["id"],
            "act": item["act"],
            "start": start,
            "end": end,
            "dur": round(item["dur"], 3),
            "style": item.get("style", "normal"),
            "sub1": item.get("sub1", item["text"]),
            "sub2": item.get("sub2", ""),
            "text": item["text"],
        }
        if "sfx" in item:
            entry["sfx"] = item["sfx"]
        timeline.append(entry)
        inputs.extend(["-i", item["wav"]])
        delay_ms = int(round(start * 1000))
        filter_parts.append(f"[{idx}:a]adelay={delay_ms}|{delay_ms}[a{idx}]")
        cursor = end + float(item.get("pause", 0.28))

    total_dur = round(cursor + tail_pad, 3)
    mix_inputs = "".join(f"[a{i}]" for i in range(len(lines)))
    fc = (
        ";".join(filter_parts)
        + f";{mix_inputs}amix=inputs={len(lines)}:duration=longest:normalize=0,"
        f"apad=whole_dur={total_dur}[out]"
    )

    voice_wav = os.path.join(project_dir, "voice.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            *inputs,
            "-filter_complex", fc,
            "-map", "[out]",
            "-ar", "44100", "-ac", "2",
            voice_wav,
        ],
        check=True,
    )

    # Compute exact contiguous chapter time spans for the top multi-chapter progress bar
    act_starts = {}
    for entry in timeline:
        a = entry["act"]
        if a not in act_starts:
            act_starts[a] = entry["start"]
    sorted_acts = sorted(act_starts.keys())
    chapter_names = cfg.get("chapters", {})
    chapter_ranges = []
    for i, act_num in enumerate(sorted_acts):
        c_start = 0.0 if i == 0 else act_starts[act_num]
        c_end = act_starts[sorted_acts[i + 1]] if i + 1 < len(sorted_acts) else total_dur
        label = chapter_names.get(str(act_num), chapter_names.get(act_num, f"第{act_num}节"))
        chapter_ranges.append({
            "act": act_num,
            "label": label,
            "start": round(c_start, 3),
            "end": round(c_end, 3),
        })

    meta = {
        "title": cfg.get("title", "Explainer Video"),
        "theme": cfg.get("theme", "warm-storybook"),
        "bgm_mood": cfg.get("bgm_mood", "warm-storybook"),
        "total_duration": total_dur,
        "fps": int(cfg.get("fps", 30)),
        "width": int(cfg.get("width", 1080)),
        "height": int(cfg.get("height", 1920)),
        "chapters": chapter_ranges,
        "lines": timeline,
    }
    tl_json = os.path.join(project_dir, "timeline.json")
    tl_js = os.path.join(project_dir, "timeline.js")
    with open(tl_json, "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False, indent=2)
    with open(tl_js, "w", encoding="utf-8") as fp:
        fp.write("window.__TIMELINE__ = " + json.dumps(meta, ensure_ascii=False) + ";\n")

    print(f"\nVOICE READY: {voice_wav} | total={total_dur:.2f}s | lines={len(timeline)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, help="Project output directory")
    parser.add_argument("--script", default="script.json", help="Script JSON filename inside project dir or path")
    args = parser.parse_args()

    project_dir = os.path.abspath(args.project)
    script_path = args.script if os.path.isabs(args.script) else os.path.join(project_dir, args.script)
    with open(script_path, "r", encoding="utf-8") as fp:
        cfg = json.load(fp)

    voice = cfg.get("voice", "zh-CN-XiaoxiaoNeural")
    rate = cfg.get("rate", "+8%")
    clips_dir = os.path.join(project_dir, "voice_clips")

    asyncio.run(synth_clips(cfg["lines"], clips_dir, voice, rate))
    build_voice_and_timeline(project_dir, cfg)


if __name__ == "__main__":
    main()
