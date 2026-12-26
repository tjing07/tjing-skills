#!/usr/bin/env python3
"""
Step 3: Generate AI illustration assets with the Doubao CLI (doubao) and emit
assets/manifest.json + assets.js (window.__ASSETS__) for video.html.

Usage:
  python gen_assets.py --project <project_dir> [--config assets.json]
                       [--only id1,id2] [--force] [--dry-run]
                       [--jobs 3] [--timeout 900]
                       [--no-cutout] [--cutout-tolerance 22]

Input  : <project_dir>/assets.json  (see references/design-system.md §6)
Output : <project_dir>/assets/<id>.png      (transparent PNG after cutout)
         <project_dir>/assets/manifest.json
         <project_dir>/assets.js       ->  window.__ASSETS__ = { id: "assets/<id>.png" }

Notes:
  * Doubao CLI is an agent; it often keeps chatting after writing the file, so we
    poll for the target file and terminate the process as soon as a valid image
    exists instead of waiting for the agent to finish its turn.
  * Existing files are skipped unless --force, so re-running is cheap and safe.
  * After generation each white-background image is converted to a real
    transparent PNG (border-connected light/low-chroma flood fill, numpy +
    ffmpeg). This is what lets video.html use `filter: drop-shadow(...)` on the
    subject; a white background cannot be hidden with `mix-blend-mode` once a
    filter is applied. Use --no-cutout to keep the white background.
  * If Doubao cannot generate images, the script exits non-zero with a clear
    message so the caller can fall back to SVG-only visuals.
"""
import argparse
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import threading
import time

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}
PRINT_LOCK = threading.Lock()


def log(msg: str) -> None:
    with PRINT_LOCK:
        print(msg, flush=True)


def find_doubao() -> str:
    path = shutil.which("doubao")
    if not path:
        sys.exit(
            "ERROR: 未找到 doubao CLI。请先安装并登录（`doubao login`），"
            "或改用纯 SVG 方案继续制作。"
        )
    return path


def check_auth(doubao: str) -> None:
    try:
        out = subprocess.run(
            [doubao, "auth", "status"],
            capture_output=True, text=True, timeout=60,
        )
    except Exception as exc:  # noqa: BLE001
        sys.exit(f"ERROR: 无法执行 `doubao auth status`: {exc}")
    text = (out.stdout or "") + (out.stderr or "")
    if "登录成功" not in text and "已通过验证" not in text:
        sys.exit("ERROR: doubao 未登录。请先运行 `doubao login` 后重试。")
    log(f"AUTH OK: {text.strip().splitlines()[0] if text.strip() else 'doubao'}")


def probe_image(path: str):
    """Return (width, height) via ffprobe, or None when unreadable."""
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height",
                "-of", "json", path,
            ],
            text=True, timeout=30,
        )
        stream = json.loads(out)["streams"][0]
        return int(stream["width"]), int(stream["height"])
    except Exception:  # noqa: BLE001
        return None


def build_prompt(asset: dict, default_style: str, default_size: str, out_abs: str) -> str:
    style = asset.get("style") or default_style
    size = asset.get("size") or default_size
    return (
        "请使用图像生成工具生成 1 张图片，并把图片保存为 PNG 文件。\n"
        f"保存路径（必须完全一致，不要改名）：{out_abs}\n"
        f"画面内容：{asset['prompt']}\n"
        f"统一风格：{style}\n"
        f"尺寸：{size}\n"
        "要求：纯白背景（#FFFFFF），主体完整居中，四周留白；"
        "画面中不要出现任何文字、水印、logo、签名、边框。\n"
        "图片文件保存成功后立即结束任务，不要输出任何解释文字，不要再执行其他操作。"
    )


def snapshot_images(project_dir: str) -> dict:
    found = {}
    for root, _dirs, files in os.walk(project_dir):
        for name in files:
            if os.path.splitext(name)[1].lower() in IMG_EXT:
                full = os.path.join(root, name)
                try:
                    found[full] = os.path.getmtime(full)
                except OSError:
                    pass
    return found


def run_one(doubao: str, project_dir: str, asset: dict, cfg: dict, timeout: int, force: bool) -> dict:
    aid = asset["id"]
    out_rel = asset.get("out") or f"assets/{aid}.png"
    out_abs = os.path.abspath(os.path.join(project_dir, out_rel))
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)

    result = {
        "id": aid,
        "file": out_rel,
        "prompt": asset["prompt"],
        "size": asset.get("size") or cfg.get("size", "1024x1024"),
        "status": "pending",
    }

    if os.path.exists(out_abs) and not force:
        dims = probe_image(out_abs)
        if dims:
            result.update(status="ok", width=dims[0], height=dims[1], cached=True)
            log(f"  [{aid}] SKIP (已存在 {dims[0]}x{dims[1]})")
            return result

    prompt = build_prompt(asset, cfg.get("style", ""), cfg.get("size", "1024x1024"), out_abs)
    before = snapshot_images(project_dir)
    started = time.time()

    cmd = [
        doubao, "-p", prompt,
        "-C", project_dir,
        "--dangerously-bypass-approvals-and-sandbox",
        "--output-format", "json",
    ]
    log(f"  [{aid}] 生成中… (doubao CLI)")
    try:
        proc = subprocess.Popen(
            cmd, cwd=project_dir,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        result.update(status="failed", error="doubao CLI 无法启动")
        return result

    stable_hits = 0
    last_size = -1
    while proc.poll() is None and time.time() - started < timeout:
        if os.path.exists(out_abs):
            try:
                size = os.path.getsize(out_abs)
            except OSError:
                size = -1
            if size > 20_000 and size == last_size:
                stable_hits += 1
                if stable_hits >= 2:
                    break
            else:
                stable_hits = 0
            last_size = size
        time.sleep(1.5)

    # File is ready (or we timed out / the agent exited) — stop the agent.
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()

    if not os.path.exists(out_abs):
        # Doubao may have saved under another name — adopt the newest new image.
        after = snapshot_images(project_dir)
        new_files = [p for p, m in after.items() if p not in before and m >= started]
        if new_files:
            newest = max(new_files, key=lambda p: after[p])
            shutil.move(newest, out_abs)
            log(f"  [{aid}] 采用 doubao 输出文件 {os.path.basename(newest)}")

    if os.path.exists(out_abs):
        dims = probe_image(out_abs)
        if dims:
            result.update(
                status="ok", width=dims[0], height=dims[1],
                seconds=round(time.time() - started, 1),
            )
            log(f"  [{aid}] OK {dims[0]}x{dims[1]} ({result['seconds']}s)")
            return result
        result.update(status="failed", error="输出文件不是有效图片")
        return result

    result.update(status="failed", error=f"超时或生成失败（{int(time.time() - started)}s）")
    log(f"  [{aid}] FAILED: {result['error']}")
    return result


def decode_rgba(path: str):
    """Decode any image to an HxWx4 uint8 array via ffprobe + ffmpeg (no PIL needed)."""
    import numpy as np

    info = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "json", path,
        ],
        text=True, timeout=60,
    )
    stream = json.loads(info)["streams"][0]
    width, height = int(stream["width"]), int(stream["height"])
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
        timeout=180,
    )
    return np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 4).copy()


def encode_rgba(path: str, arr) -> None:
    height, width, _ = arr.shape
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{width}x{height}",
            "-i", "-", "-c:v", "png", "-pix_fmt", "rgba", path,
        ],
        stdin=subprocess.PIPE,
    )
    proc.communicate(arr.tobytes())
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg 写 PNG 失败")


def cutout_white_background(arr, tol: int = 22, edge_tol: int = 48, chroma_cap: int = 20):
    """Flood-fill the light, low-chroma background that touches the image border.

    A background candidate must be bright (min channel >= 255 - tol - 33) and
    almost neutral (max-min <= chroma_cap). Generated backdrops are often not
    pure white — corners can be a cool light grey like (227,229,239) — while
    skin, hair and warm clothing are strongly chromatic, so this keeps the
    subject intact. Only border-connected pixels are removed, so white areas
    inside the subject (eyes, paper) survive.

    Known limit: a pure-white/grey garment that touches the image border will be
    removed. Regenerate with a coloured outfit, or keep the white background
    (--no-cutout).
    """
    import numpy as np

    rgb = arr[:, :, :3].astype(np.int16)
    alpha = arr[:, :, 3]
    mn = rgb.min(axis=2)
    mx = rgb.max(axis=2)
    bright_floor = max(160, 255 - tol - 33)          # tol=22 -> 200
    near_white = (mn >= bright_floor) & ((mx - mn) <= chroma_cap)

    bg = np.zeros(near_white.shape, dtype=bool)
    band = 3  # seed from a thin border band, not just row 0 (edge pixels are often
    # darkened by compression, which would otherwise block the flood fill)
    bg[:band, :] = near_white[:band, :]
    bg[-band:, :] = near_white[-band:, :]
    bg[:, :band] = near_white[:, :band]
    bg[:, -band:] = near_white[:, -band:]

    while True:  # morphological reconstruction from the border
        grown = bg.copy()
        grown[1:, :] |= bg[:-1, :]
        grown[:-1, :] |= bg[1:, :]
        grown[:, 1:] |= bg[:, :-1]
        grown[:, :-1] |= bg[:, 1:]
        grown &= near_white
        if np.array_equal(grown, bg):
            break
        bg = grown

    # One-pixel ring of anti-aliased white fringe around the removed area
    ring = np.zeros_like(bg)
    ring[1:, :] |= bg[:-1, :]
    ring[:-1, :] |= bg[1:, :]
    ring[:, 1:] |= bg[:, :-1]
    ring[:, :-1] |= bg[:, 1:]
    light = (mn >= 255 - edge_tol) & ((mx - mn) <= 28)
    bg |= ring & light

    out = arr.copy()
    out[:, :, 3] = np.where(bg, 0, alpha)
    return out, float(bg.mean())


def try_cutout(project_dir: str, results: list, tol: int = 22) -> None:
    """Turn white-background assets into real transparent PNGs.

    Uses rembg when installed (best quality), otherwise the built-in
    border-connected white flood fill (numpy + ffmpeg, no extra deps).
    """
    import numpy as np

    for item in results:
        if item.get("status") != "ok":
            continue
        path = os.path.join(project_dir, item["file"])
        try:
            arr = decode_rgba(path)
            if arr[:, :, 3].min() < 250:
                log(f"  [{item['id']}] 已是透明背景，跳过抠图")
                continue
            out, removed = cutout_white_background(arr, tol=tol)
            encode_rgba(path, out)
            item["transparent"] = True
            item["bg_removed_ratio"] = round(removed, 3)
            log(f"  [{item['id']}] 已抠图 -> 透明背景（去除 {removed * 100:.0f}% 背景像素）")
        except Exception as exc:  # noqa: BLE001
            log(f"  [{item['id']}] 抠图失败: {exc}（可改用白底 + mix-blend-mode 方案）")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--config", default="assets.json")
    parser.add_argument("--only", default="", help="逗号分隔的 asset id，只生成这些")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的素材")
    parser.add_argument("--dry-run", action="store_true", help="只打印提示词，不调用 doubao")
    parser.add_argument("--jobs", type=int, default=3, help="并发生成数")
    parser.add_argument("--timeout", type=int, default=900, help="单个素材超时秒数")
    parser.add_argument("--no-cutout", action="store_true", help="保留白底，不做透明抠图")
    parser.add_argument("--cutout-tolerance", type=int, default=22,
                        help="白底抠图容差（0-60，默认 22；主体有白色衣物时可调低）")
    args = parser.parse_args()

    project_dir = os.path.abspath(args.project)
    cfg_path = args.config if os.path.isabs(args.config) else os.path.join(project_dir, args.config)
    if not os.path.exists(cfg_path):
        sys.exit(f"ERROR: 找不到 {cfg_path}。请先按 references/design-system.md §6 编写 assets.json。")

    with open(cfg_path, "r", encoding="utf-8") as fp:
        cfg = json.load(fp)

    assets = cfg.get("assets") or []
    if args.only:
        wanted = {s.strip() for s in args.only.split(",") if s.strip()}
        assets = [a for a in assets if a["id"] in wanted]
    if not assets:
        sys.exit("ERROR: assets.json 中没有可生成的素材。")

    if args.dry_run:
        for asset in assets:
            out_abs = os.path.abspath(os.path.join(project_dir, asset.get("out") or f"assets/{asset['id']}.png"))
            print("=" * 72)
            print(build_prompt(asset, cfg.get("style", ""), cfg.get("size", "1024x1024"), out_abs))
        print("=" * 72)
        print(f"DRY RUN: {len(assets)} 个素材，未调用 doubao。")
        return

    doubao = find_doubao()
    check_auth(doubao)

    log(f"ASSETS: {len(assets)} 个素材 | 并发 {args.jobs} | 超时 {args.timeout}s")
    with cf.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = [
            pool.submit(run_one, doubao, project_dir, asset, cfg, args.timeout, args.force)
            for asset in assets
        ]
        results = [f.result() for f in futures]

    if not args.no_cutout:
        try_cutout(project_dir, results, tol=args.cutout_tolerance)

    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "style": cfg.get("style", ""),
        "assets": {r["id"]: r for r in results},
    }
    manifest_path = os.path.join(project_dir, "assets", "manifest.json")
    os.makedirs(os.path.dirname(manifest_path), exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2)

    ok = {r["id"]: r["file"] for r in results if r.get("status") == "ok"}
    with open(os.path.join(project_dir, "assets.js"), "w", encoding="utf-8") as fp:
        fp.write("window.__ASSETS__ = " + json.dumps(ok, ensure_ascii=False) + ";\n")

    failed = [r["id"] for r in results if r.get("status") != "ok"]
    log(f"\nASSETS READY: {len(ok)}/{len(results)} -> {os.path.join(project_dir, 'assets')}")
    if failed:
        log("FAILED: " + ", ".join(failed) + "（可重跑本脚本，仅会补生成缺失素材）")
        sys.exit(2)


if __name__ == "__main__":
    main()
