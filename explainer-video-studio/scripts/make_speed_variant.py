#!/usr/bin/env python3
"""
Build a voice-speed variant (e.g. 1.2x) of an existing explainer-video project.

Everything happens locally on the cached voice clips — no TTS network call:

  1. restore the 1.0x baseline (`voice_clips/`, `script.json`) from `<project>/backup_1x/`
     when that backup exists; otherwise create the backup from the current state
  2. time-stretch every cached voice clip with ffmpeg `atempo` (pitch preserved)
  3. scale every `sfx.offset` in script.json by 1/speed
  4. re-run gen_voice.py (clips are cached, so it only re-measures durations and
     rebuilds voice.wav + timeline.json + timeline.js)
  5. re-run gen_audio_mix.py (BGM keeps its original tempo; SFX follow the new timeline)
  6. set the `SPEED` constant in video.html (speech-synced offsets there are
     multiplied by `K = 1 / SPEED` — see references/design-system.md §10)

Pauses between lines are intentionally left untouched, so the variant is slightly
longer than duration/speed.

⚠ Content edits made while the project is in a variant state are overwritten on the
next run: script.json and voice_clips/ are restored from the backup. Make script
changes at the 1.0x baseline, or update <project>/backup_1x/ in the same step.

Then render the variant:

  node "<SKILL_DIR>/scripts/render_video.mjs" --project <dir> --out "<topic>_9x16_1.2x.mp4"

Usage:
  python make_speed_variant.py --project <project_dir> [--speed 1.2] [--backup backup_1x]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd, cwd):
    print("  $ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--speed", type=float, default=1.2, help="语音倍速（建议 1.1–1.3）")
    parser.add_argument("--backup", default="backup_1x", help="1.0x 基线备份目录名（相对 project）")
    parser.add_argument("--no-restore", action="store_true", help="不从备份还原，直接在当前素材上提速")
    args = parser.parse_args()

    speed = args.speed
    if not 0.5 <= speed <= 2.0:
        sys.exit("ERROR: --speed 需在 0.5–2.0 之间（ffmpeg atempo 范围）。")

    project = os.path.abspath(args.project)
    clips_dir = os.path.join(project, "voice_clips")
    script_path = os.path.join(project, "script.json")
    backup_dir = os.path.join(project, args.backup)
    video_html = os.path.join(project, "video.html")

    if not os.path.exists(script_path):
        sys.exit(f"ERROR: 找不到 {script_path}")

    # 1. baseline: restore from backup, or create the backup from the current state
    if not args.no_restore:
        if os.path.isdir(backup_dir):
            print(f"[1/6] 从 {args.backup}/ 还原 1.0x 基线")
            if os.path.isdir(clips_dir):
                shutil.rmtree(clips_dir)
            shutil.copytree(os.path.join(backup_dir, "voice_clips"), clips_dir)
            shutil.copy2(os.path.join(backup_dir, "script.json"), script_path)
        else:
            if not os.path.isdir(clips_dir):
                sys.exit("ERROR: 没有 voice_clips/，请先运行 gen_voice.py 生成 1.0x 配音。")
            print(f"[1/6] 未找到备份，把当前素材当作 1.0x 基线并备份到 {args.backup}/")
            print("      （若当前工程已是倍速版本，请先还原，否则会重复提速）")
            os.makedirs(backup_dir, exist_ok=True)
            shutil.copytree(clips_dir, os.path.join(backup_dir, "voice_clips"), dirs_exist_ok=True)
            shutil.copy2(script_path, os.path.join(backup_dir, "script.json"))
    else:
        print("[1/6] 跳过还原，直接在当前素材上提速")

    clips = sorted(
        f for f in os.listdir(clips_dir) if f.startswith("line_") and f.endswith(".wav")
    )
    if not clips:
        sys.exit("ERROR: voice_clips/ 里没有 line_XX.wav")

    # 2. time-stretch the cached clips
    print(f"[2/6] atempo={speed} 提速 {len(clips)} 个配音片段（保持音高）")
    for name in clips:
        src = os.path.join(clips_dir, name)
        tmp = src + ".tmp.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", src,
             "-af", f"atempo={speed}", "-ar", "44100", "-ac", "1", tmp],
            check=True,
        )
        os.replace(tmp, src)

    # 3. scale SFX offsets so cues stay on the same word
    with open(script_path, "r", encoding="utf-8") as fp:
        cfg = json.load(fp)
    scaled = 0
    for line in cfg.get("lines", []):
        for cue in line.get("sfx", []):
            cue["offset"] = round(float(cue.get("offset", 0.2)) / speed, 2)
            scaled += 1
    with open(script_path, "w", encoding="utf-8") as fp:
        json.dump(cfg, fp, ensure_ascii=False, indent=2)
    print(f"[3/6] 缩放 {scaled} 个音效 offset（×{1 / speed:.3f}）")

    # 4. rebuild voice.wav + timeline (clips are cached → no network)
    print("[4/6] 重建 voice.wav 与 timeline")
    run([sys.executable, os.path.join(SKILL_DIR, "scripts", "gen_voice.py"), "--project", project], project)

    # 5. rebuild master audio (BGM keeps its original tempo)
    print("[5/6] 重建 master_audio.wav（BGM 保持原速）")
    run([sys.executable, os.path.join(SKILL_DIR, "scripts", "gen_audio_mix.py"), "--project", project], project)

    # 6. point video.html at this speed
    print(f"[6/6] 设置 video.html 的 SPEED = {speed}")
    if os.path.exists(video_html):
        with open(video_html, "r", encoding="utf-8") as fp:
            html = fp.read()
        new_html, n = re.subn(r"const\s+SPEED\s*=\s*[0-9.]+\s*;", f"const SPEED = {speed};", html)
        if n:
            with open(video_html, "w", encoding="utf-8") as fp:
                fp.write(new_html)
            print(f"      已更新 {n} 处 SPEED 常量")
        else:
            print("      未找到 `const SPEED = …;`，请手动在 video.html 顶部添加：")
            print(f"      const SPEED = {speed}; const K = 1 / SPEED;  // 说话节奏偏移乘 K")
    else:
        print("      未找到 video.html，请手动设置 SPEED 常量")

    tag = f"{speed:g}x"
    print(f"\nSPEED VARIANT READY ({tag}). 接下来渲染：")
    print(f'  node "{os.path.join(SKILL_DIR, "scripts", "render_video.mjs")}" --project "{project}" --out "<topic>_9x16_{tag}.mp4"')
    print("  渲染前先跑一次 --preview 检查音画同步点（气泡、选项高亮、换句等）。")


if __name__ == "__main__":
    main()
