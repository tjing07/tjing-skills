#!/usr/bin/env python3
"""
Mix a background-music bed with sidechain ducking under the voiceover, plus the
timeline-synced SFX from gen_audio_mix.py, into a stereo 44.1 kHz master.

Why this exists: gen_audio_mix.py places the bed ~10 dB under the voice with no
ducking, which many viewers read as "no music at all". Raising the level alone
masks the narration. This mixer keeps the bed audible in the pauses and drops it
under speech.

Moods:
  piano-guitar  plucked Karplus-Strong guitar arpeggios + additive piano + light percussion (default)
  kalimba      the bundled warm-storybook bed from gen_audio_mix.py, with ducking

Usage:
  python mix_bgm_ducked.py --project <dir> [--mood piano-guitar|kalimba]
                           [--out master_audio.wav] [--bgm-db -33] [--duck-db 7]

--bgm-db   bed RMS in the pauses (default -33 dB: ~14 dB under the voice there)
--duck-db  how far the bed drops while someone is speaking (default 7 dB)

Start conservative (15–19 dB under the voice during speech) and let the user tune.
The script prints the measured voice / bed levels and the master peak.
"""
import argparse
import json
import math
import os
import sys
import wave

import numpy as np

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS_DIR)
import gen_audio_mix as g  # noqa: E402

SR = g.SR
BPM = 108.0
STEP = 60.0 / BPM / 2.0  # one eighth note

CHORDS = {
    "C": {"bass": 48, "tones": [60, 64, 67, 72]},
    "G": {"bass": 55, "tones": [59, 62, 67, 71]},
    "Am": {"bass": 57, "tones": [57, 60, 64, 69]},
    "F": {"bass": 53, "tones": [57, 60, 65, 69]},
}
FORM = ["C", "G", "Am", "F", "C", "G", "F", "G"]
ARP = [0, 2, 1, 3, 2, 1, 3, 2]
MELODY = {
    "C": [None, None, 76, None, 79, None, 76, None],
    "G": [None, None, 74, None, 71, None, 74, None],
    "Am": [None, None, 72, None, 76, None, 72, None],
    "F": [None, None, 69, None, 72, None, 69, None],
}


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def pluck(freq, dur=1.1, decay=0.996, seed=0):
    """Karplus-Strong plucked string, vectorised one period at a time."""
    rng = np.random.default_rng(100 + seed)
    n = int(SR * dur)
    period = max(2, int(round(SR / freq)))
    periods = n // period + 1
    buf = rng.uniform(-1, 1, period)
    for _ in range(4):  # round off the excitation → softer, nylon-like pluck
        buf = 0.5 * (buf + np.roll(buf, 1))
    buf -= buf.mean()
    out = np.empty(periods * period)
    for k in range(periods):
        out[k * period:(k + 1) * period] = buf
        buf = decay * 0.5 * (buf + np.roll(buf, 1))
    out = out[:n]
    out *= np.clip(np.arange(n) / (0.002 * SR), 0, 1)
    return out / (np.abs(out).max() + 1e-9)


def piano(freq, dur=1.5, vel=1.0):
    """Mellow additive piano: slightly inharmonic partials, faster decay up high."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for h in range(1, 9):
        fh = freq * h * math.sqrt(1 + 0.0003 * h * h)
        if fh > SR * 0.45:
            break
        sig += (1.0 / h ** 1.15) * np.sin(2 * np.pi * fh * t) * np.exp(-t * (1.8 + 0.75 * h))
    sig *= np.clip(t / 0.005, 0, 1)
    return sig * vel / 2.2


def kick():
    n = int(SR * 0.14)
    t = np.arange(n) / SR
    f = 55 + 70 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22) * np.clip(t / 0.002, 0, 1)


def synth_piano_guitar(n_total, dur):
    L = np.zeros(n_total)
    R = np.zeros(n_total)
    rng = np.random.default_rng(7)

    def put(sig, t_sec, gain, pan):
        i0 = int(round(t_sec * SR))
        if i0 < 0 or i0 >= n_total:
            return
        ln = min(len(sig), n_total - i0)
        L[i0:i0 + ln] += sig[:ln] * gain * math.sqrt(0.5 * (1 - pan))
        R[i0:i0 + ln] += sig[:ln] * gain * math.sqrt(0.5 * (1 + pan))

    t_cur, step_idx = 0.0, 0
    kick_sig = kick()
    while t_cur < dur - 0.6:
        bar = (step_idx // 8) % len(FORM)
        b = step_idx % 8
        name = FORM[bar]
        ch = CHORDS[name]
        human = float(rng.uniform(-0.006, 0.006))

        # plucked guitar arpeggio (accent on the beat)
        tone = ch["tones"][ARP[b]]
        put(pluck(midi(tone), 1.1, seed=step_idx), t_cur + human, 0.95 if b % 2 == 0 else 0.62, -0.28)

        # piano: chord stab on 1, lighter answer on 3, sparse melody on top
        if b == 0:
            for m in (ch["tones"][1], ch["tones"][2], ch["tones"][3]):
                put(piano(midi(m), 1.6, 0.5), t_cur, 1.0, 0.25)
        elif b == 4:
            for m in (ch["tones"][2], ch["tones"][3]):
                put(piano(midi(m), 1.2, 0.34), t_cur, 1.0, 0.25)
        mel = MELODY[name][b]
        if mel is not None:
            put(piano(midi(mel), 1.3, 0.55), t_cur, 1.0, 0.18)

        # bass + light percussion
        if b in (0, 4):
            put(g.soft_bass(midi(ch["bass"]), 1.4, warm=True), t_cur, 0.9 if b == 0 else 0.6, 0.0)
            put(kick_sig, t_cur, 0.42, 0.0)
        if b in (2, 6):
            put(g.soft_tick(hi=True), t_cur, 0.35, -0.1)
        put(g.soft_shaker(), t_cur, 0.24 if b % 2 else 0.11, 0.15)

        t_cur += STEP
        step_idx += 1

    t_arr = np.linspace(0, dur, n_total, endpoint=False)
    env = np.clip(t_arr / 1.0, 0, 1) * np.clip((dur - t_arr) / 1.8, 0, 1)
    return L * env, R * env


def rms_db(x):
    return 20 * math.log10(float(np.sqrt(np.mean(np.square(x)))) + 1e-12)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--mood", default="piano-guitar", choices=["piano-guitar", "kalimba"])
    ap.add_argument("--out", default="master_audio.wav")
    ap.add_argument("--bgm-db", type=float, default=-33.0, help="bed RMS in the pauses")
    ap.add_argument("--duck-db", type=float, default=7.0, help="how far the bed drops under speech")
    args = ap.parse_args()

    project = os.path.abspath(args.project)
    with open(os.path.join(project, "timeline.json"), "r", encoding="utf-8") as fp:
        tl = json.load(fp)
    dur = float(tl["total_duration"])

    with wave.open(os.path.join(project, "voice.wav"), "rb") as wf:
        n_ch = wf.getnchannels()
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
    vL, vR = (raw[0::2], raw[1::2]) if n_ch == 2 else (raw, raw)

    n_total = max(len(vL), int(round(dur * SR)))
    L = np.zeros(n_total)
    R = np.zeros(n_total)
    L[:len(vL)] += vL * 1.14
    R[:len(vR)] += vR * 1.14
    voice_mono = 0.5 * (L + R)

    # --- bed: synthesise, normalise to the pause level, then duck under speech
    if args.mood == "kalimba":
        bL, bR = g.synth_bgm(n_total, dur, "warm-storybook")
    else:
        bL, bR = synth_piano_guitar(n_total, dur)
    mono = 0.5 * (bL + bR)
    scale = 10 ** (args.bgm_db / 20) / (float(np.sqrt(np.mean(mono ** 2))) + 1e-12)
    bL *= scale
    bR *= scale

    win = int(0.03 * SR)
    env = np.sqrt(np.convolve(voice_mono ** 2, np.ones(win) / win, mode="same"))
    active = (env > 10 ** (-42 / 20)).astype(np.float64)
    smooth_win = int(0.25 * SR)
    duck = np.convolve(active, np.ones(smooth_win) / smooth_win, mode="same")
    gain = 10 ** (-(args.duck_db * duck) / 20)
    bL *= gain
    bR *= gain

    L += bL
    R += bR

    # --- SFX: the same cues gen_audio_mix.py places
    def add_sfx(t_sec, kind, gain_, pan=0.0, seed=0):
        sig = g.make_sfx(kind, seed=seed)
        i0 = int(round(t_sec * SR))
        if i0 < 0 or i0 >= n_total:
            return
        ln = min(len(sig), n_total - i0)
        L[i0:i0 + ln] += sig[:ln] * gain_ * math.sqrt(0.5 * (1.0 - pan))
        R[i0:i0 + ln] += sig[:ln] * gain_ * math.sqrt(0.5 * (1.0 + pan))

    for idx, ch in enumerate(tl.get("chapters", [])):
        if idx == 0:
            add_sfx(0.25, "bubble", 0.16, 0.0, idx)
        else:
            add_sfx(ch["start"], "whoosh", 0.16, 0.0, idx)

    for idx, ln in enumerate(tl.get("lines", [])):
        if ln.get("sfx"):
            for s_idx, cue in enumerate(ln["sfx"]):
                add_sfx(ln["start"] + float(cue.get("offset", 0.2)), cue.get("type", "bubble"),
                        float(cue.get("gain", 0.18)), float(cue.get("pan", 0.0)), idx * 10 + s_idx)
        elif ln.get("style") == "gold":
            add_sfx(ln["start"] + min(0.5, ln["dur"] * 0.25), "sparkle", 0.20, 0.0, idx)

    L = np.tanh(L * 1.05) * 0.94
    R = np.tanh(R * 1.05) * 0.94
    pcm = (np.clip(np.stack([L, R], axis=1), -1.0, 1.0) * 32767.0).astype(np.int16)

    out = os.path.join(project, args.out)
    with wave.open(out, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    speech = duck > 0.5
    bed = 0.5 * (bL + bR)
    print(f"BGMMIX READY ({args.mood}): {out} ({n_total / SR:.2f}s)")
    print(f"  voice RMS {rms_db(voice_mono[speech]):.1f} dB | bed under speech {rms_db(bed[speech]):.1f} dB "
          f"({rms_db(voice_mono[speech]) - rms_db(bed[speech]):.1f} dB below) | bed in pauses {rms_db(bed[~speech]):.1f} dB")
    print(f"  master peak {20 * math.log10(float(np.abs(pcm).max()) / 32767.0):.1f} dBFS")


if __name__ == "__main__":
    main()
