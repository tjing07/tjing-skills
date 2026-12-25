#!/usr/bin/env python3
"""
Step 2: Synthesize royalty-free DSP background music + timeline-synced interactive SFX
and mix with voice.wav into stereo 44.1kHz master_audio.wav.

Supported BGM moods (via timeline.json -> bgm_mood or --mood):
  - warm-storybook : Cheerful C-major kalimba + music-box sparkle (great for kids/parents/psychology)
  - mystery-logic  : Crisp A-minor plucked marimba + clock pulse (great for logic/cognitive bias/science)

Optional per-line SFX cues in script.json (under line["sfx"] = [{"type": "...", "offset": 0.3, "gain": 0.2, "pan": 0.0}]):
  bubble | sparkle | pop | stamp | ding | whoosh | drop

Usage:
  python gen_audio_mix.py --project <project_dir> [--mood warm-storybook|mystery-logic]
"""
import argparse
import json
import math
import os
import wave
import numpy as np

SR = 44100


def warm_kalimba(freq, dur_s=0.55):
    n = int(SR * dur_s)
    tt = np.linspace(0, dur_s, n, endpoint=False)
    sig = (
        0.75 * np.sin(2 * np.pi * freq * tt) * np.exp(-tt * 5.8)
        + 0.22 * np.sin(2 * np.pi * freq * 2.0 * tt) * np.exp(-tt * 10.5)
        + 0.06 * np.sin(2 * np.pi * freq * 3.0 * tt) * np.exp(-tt * 18.0)
    )
    return sig * np.clip(tt / 0.005, 0, 1)


def marimba_note(freq, dur_s=0.40):
    n = int(SR * dur_s)
    tt = np.linspace(0, dur_s, n, endpoint=False)
    sig = (
        0.72 * np.sin(2 * np.pi * freq * tt) * np.exp(-tt * 7.5)
        + 0.22 * np.sin(2 * np.pi * freq * 2.0 * tt) * np.exp(-tt * 14.0)
        + 0.08 * np.sin(2 * np.pi * freq * 4.0 * tt) * np.exp(-tt * 28.0)
    )
    return sig * np.clip(tt / 0.004, 0, 1)


def soft_bass(freq, dur_s=1.6, warm=True):
    n = int(SR * dur_s)
    tt = np.linspace(0, dur_s, n, endpoint=False)
    body = 0.8 * np.sin(2 * np.pi * freq * tt) + (0.2 * np.sin(2 * np.pi * freq * 2 * tt) if warm else 0.0)
    return body * np.exp(-tt * (1.9 if warm else 2.4)) * np.clip(tt / 0.02, 0, 1)


def soft_tick(hi=False):
    n = int(SR * 0.05)
    tt = np.linspace(0, 0.05, n, endpoint=False)
    return np.sin(2 * np.pi * (1650 if hi else 1100) * tt) * np.exp(-tt * 90.0)


def soft_shaker():
    rng = np.random.default_rng(12)
    n = int(SR * 0.045)
    tt = np.linspace(0, 0.045, n, endpoint=False)
    return rng.standard_normal(n) * np.exp(-tt * 110.0)


def make_sfx(kind, seed=0):
    rng = np.random.default_rng(77 + seed)
    if kind == "bubble":
        n = int(SR * 0.11)
        tt = np.linspace(0, 0.11, n, endpoint=False)
        f = np.linspace(430, 900, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 22.0) * np.clip(tt / 0.004, 0, 1)
    if kind == "drop":
        n = int(SR * 0.16)
        tt = np.linspace(0, 0.16, n, endpoint=False)
        f = np.linspace(540, 310, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 16.0) * np.clip(tt / 0.004, 0, 1)
    if kind == "pop":
        n = int(SR * 0.09)
        tt = np.linspace(0, 0.09, n, endpoint=False)
        f = np.linspace(420, 920, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 28.0) * np.clip(tt / 0.003, 0, 1)
    if kind == "sparkle":
        notes = [587.33, 734.16, 880.0, 1174.66]
        total = int(SR * 0.9)
        out = np.zeros(total)
        for idx, f in enumerate(notes):
            s = warm_kalimba(f, 0.45)
            st = int(idx * 0.072 * SR)
            ln = min(len(s), total - st)
            out[st:st + ln] += s[:ln] * 0.65
        return out
    if kind == "ding":
        n = int(SR * 0.72)
        tt = np.linspace(0, 0.72, n, endpoint=False)
        return (
            0.7 * np.sin(2 * np.pi * 880 * tt) * np.exp(-tt * 4.5)
            + 0.3 * np.sin(2 * np.pi * 1320 * tt) * np.exp(-tt * 6.0)
        ) * np.clip(tt / 0.004, 0, 1)
    if kind == "stamp":
        n = int(SR * 0.35)
        tt = np.linspace(0, 0.35, n, endpoint=False)
        thud = np.sin(2 * np.pi * np.cumsum(140 * np.exp(-tt * 24) + 46) / SR) * np.exp(-tt * 9.0)
        click = rng.standard_normal(n) * np.exp(-tt * 45.0) * 0.35
        return (thud + click) * np.clip(tt / 0.002, 0, 1)
    # default: whoosh
    n = int(SR * 0.26)
    tt = np.linspace(0, 0.26, n, endpoint=False)
    w = rng.standard_normal(n)
    spec = np.fft.rfft(w)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    mask = np.exp(-0.5 * ((freqs - 1050) / 500) ** 2)
    out = np.fft.irfft(spec * mask, n=n)
    out /= (np.max(np.abs(out)) + 1e-9)
    return out * (np.sin(np.pi * tt / 0.26) ** 1.5)


def synth_bgm(N, DUR, mood):
    bgm_L = np.zeros(N, dtype=np.float64)
    bgm_R = np.zeros(N, dtype=np.float64)

    if mood == "mystery-logic":
        bpm = 112.0
        chords = [
            [220.00, 261.63, 329.63, 440.00],  # Am
            [174.61, 220.00, 261.63, 349.23],  # F
            [146.83, 220.00, 293.66, 349.23],  # Dm
            [164.81, 246.94, 329.63, 392.00],  # Em
        ]
        pattern = [0, 2, 1, 3, 2, 1, 2, 0]
    else:
        bpm = 104.0
        chords = [
            [261.63, 329.63, 392.00, 523.25],  # C
            [196.00, 293.66, 392.00, 493.88],  # G
            [220.00, 261.63, 329.63, 440.00],  # Am
            [174.61, 261.63, 349.23, 440.00],  # F
        ]
        pattern = [0, 1, 2, 3, 2, 1, 3, 2]

    step = 60.0 / bpm / 2.0
    t_cur = 0.0
    step_idx = 0
    while t_cur < DUR - 0.6:
        bar = (step_idx // 8) % len(chords)
        b = step_idx % 8
        ch = chords[bar]
        note = marimba_note(ch[pattern[b]], 0.42) if mood == "mystery-logic" else warm_kalimba(ch[pattern[b]], 0.56)
        i0 = int(round(t_cur * SR))
        ln = min(len(note), N - i0)
        pan = -0.24 if b % 2 == 0 else 0.24
        bgm_L[i0:i0 + ln] += note[:ln] * 0.080 * math.sqrt(0.5 * (1 - pan))
        bgm_R[i0:i0 + ln] += note[:ln] * 0.080 * math.sqrt(0.5 * (1 + pan))

        if mood == "mystery-logic" and b % 2 == 0:
            tk = soft_tick(hi=(b == 0))
            ln2 = min(len(tk), N - i0)
            bgm_L[i0:i0 + ln2] += tk[:ln2] * 0.030
            bgm_R[i0:i0 + ln2] += tk[:ln2] * 0.030
        elif mood != "mystery-logic":
            if b in (0, 4):
                bell = warm_kalimba(ch[3] * 2.0, 0.70)
                lnb = min(len(bell), N - i0)
                bgm_L[i0:i0 + lnb] += bell[:lnb] * 0.025
                bgm_R[i0:i0 + lnb] += bell[:lnb] * 0.025
            if b in (2, 6):
                sh = soft_shaker()
                ln4 = min(len(sh), N - i0)
                bgm_L[i0:i0 + ln4] += sh[:ln4] * 0.020
                bgm_R[i0:i0 + ln4] += sh[:ln4] * 0.020

        if b == 0:
            bs = soft_bass(ch[0] * 0.5, 1.8, warm=(mood != "mystery-logic"))
            ln3 = min(len(bs), N - i0)
            bgm_L[i0:i0 + ln3] += bs[:ln3] * 0.088
            bgm_R[i0:i0 + ln3] += bs[:ln3] * 0.088

        t_cur += step
        step_idx += 1

    t_arr = np.linspace(0, DUR, N, endpoint=False)
    env = np.clip(t_arr / 1.0, 0, 1) * np.clip((DUR - t_arr) / 1.8, 0, 1)
    return bgm_L * env, bgm_R * env


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--mood", default=None, help="Override bgm_mood from timeline.json")
    args = parser.parse_args()

    project_dir = os.path.abspath(args.project)
    with open(os.path.join(project_dir, "timeline.json"), "r", encoding="utf-8") as fp:
        tl = json.load(fp)

    mood = args.mood or tl.get("bgm_mood", "warm-storybook")
    DUR = float(tl["total_duration"])

    with wave.open(os.path.join(project_dir, "voice.wav"), "rb") as wf:
        n_ch = wf.getnchannels()
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
        vL, vR = (raw[0::2], raw[1::2]) if n_ch == 2 else (raw, raw)

    N = max(len(vL), int(round(DUR * SR)))
    L = np.zeros(N, dtype=np.float64)
    R = np.zeros(N, dtype=np.float64)
    L[:len(vL)] += vL * 1.14
    R[:len(vR)] += vR * 1.14

    bgm_L, bgm_R = synth_bgm(N, DUR, mood)
    L += bgm_L
    R += bgm_R

    def add_sfx(t_sec, kind, gain=0.18, pan=0.0, seed=0):
        sig = make_sfx(kind, seed=seed)
        i0 = int(round(t_sec * SR))
        if i0 < 0 or i0 >= N:
            return
        ln = min(len(sig), N - i0)
        L[i0:i0 + ln] += sig[:ln] * gain * math.sqrt(0.5 * (1.0 - pan))
        R[i0:i0 + ln] += sig[:ln] * gain * math.sqrt(0.5 * (1.0 + pan))

    # Automatic chapter transition whooshes
    for idx, ch in enumerate(tl.get("chapters", [])):
        if idx == 0:
            add_sfx(0.25, "bubble" if mood == "warm-storybook" else "whoosh", 0.16, 0.0, idx)
        else:
            add_sfx(ch["start"], "whoosh", 0.16, 0.0, idx)

    # Automatic gold-punchline chimes + explicit per-line custom sfx cues
    for idx, ln in enumerate(tl.get("lines", [])):
        if ln.get("sfx"):
            for s_idx, cue in enumerate(ln["sfx"]):
                add_sfx(
                    ln["start"] + float(cue.get("offset", 0.2)),
                    cue.get("type", "bubble"),
                    float(cue.get("gain", 0.18)),
                    float(cue.get("pan", 0.0)),
                    idx * 10 + s_idx,
                )
        elif ln.get("style") == "gold":
            add_sfx(ln["start"] + min(0.5, ln["dur"] * 0.25), "sparkle" if mood == "warm-storybook" else "ding", 0.20, 0.0, idx)

    L = np.tanh(L * 1.05) * 0.94
    R = np.tanh(R * 1.05) * 0.94
    stereo = np.stack([L, R], axis=1)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)

    out_wav = os.path.join(project_dir, "master_audio.wav")
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    print(f"MASTER AUDIO READY ({mood}): {out_wav} ({os.path.getsize(out_wav) / 1024:.1f} KB, {N / SR:.2f}s)")


if __name__ == "__main__":
    main()
