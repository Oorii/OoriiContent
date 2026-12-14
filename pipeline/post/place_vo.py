"""Lay per-shot narration clips onto the cut and retime the edit to fit them.

  python place_vo.py RENDERS_DIR VO_DIR WORDS.json AUDIO_DIR [--fps-in 15] [--lead 0.25] [--tail 0.35]
                     [--sfx-in old_sfx.txt]

RENDERS_DIR/edit.txt  cut order (SHOT [TRIM] [fb]); frames in RENDERS_DIR/<SHOT>/
VO_DIR/<SHOT>.mp3     one narration clip per shot (shots without a clip stay silent)
WORDS.json            {"S02": [["Every", 0.0, 0.27], ...], ...} word times inside each clip;
                      shots missing here get words spread over the clip by character count

Writes, in AUDIO_DIR:
  narration.wav  every clip at (shot start + lead)
  timing.json    absolute word times for subtitles.py
  edit.txt       the cut with a negative TRIM wherever a shot must hold its last frame longer
                 so its line finishes (+ tail) before the next shot starts
  sfx.txt        (with --sfx-in) cues moved with their shot
"""
import argparse
import glob
import json
import os
import subprocess


def dur(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", path])
    return float(out)


def spread(text, length):
    ws = text.split()
    total = sum(len(w) + 1 for w in ws)
    t, out = 0.0, []
    for w in ws:
        d = length * (len(w) + 1) / total
        out.append([w, t, t + d * 0.92])
        t += d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("renders"); ap.add_argument("vo"); ap.add_argument("words"); ap.add_argument("audio")
    ap.add_argument("--fps-in", type=float, default=15)
    ap.add_argument("--lead", type=float, default=0.25)
    ap.add_argument("--tail", type=float, default=0.35)
    ap.add_argument("--sfx-in")
    ap.add_argument("--text", help="ep vo json {SHOT: text} for shots without word times")
    a = ap.parse_args()

    words = json.load(open(a.words, encoding="utf-8"))
    texts = json.load(open(a.text, encoding="utf-8")) if a.text else {}
    rows = [l.split() for l in open(os.path.join(a.renders, "edit.txt")) if l.strip()]

    old_t = new_t = 0.0
    old_starts, new_starts, out_rows, timing, clips = {}, {}, [], [], []
    for r in rows:
        shot = r[0]
        tag = r[2] if len(r) > 2 else ""
        n = len(glob.glob(os.path.join(a.renders, shot, f"{shot}_*.png")))
        base = n / a.fps_in
        mp3 = os.path.join(a.vo, f"{shot}.mp3")
        length = base
        if os.path.exists(mp3):
            v = dur(mp3)
            length = max(base, a.lead + v + a.tail)
            clips.append((new_t + a.lead, mp3))
            ws = words.get(shot)
            if ws is None:
                ws = spread(texts[shot], v) if shot in texts else []
            for w, s, e in ws:
                timing.append({"word": w, "start": round(new_t + a.lead + s, 3),
                               "end": round(new_t + a.lead + e, 3)})
        extra = round(length - base, 3)
        out_rows.append(f"{shot} {-extra if extra > 0 else 0} {tag}".strip())
        old_starts[shot], new_starts[shot] = (old_t, old_t + base), new_t
        old_t += base
        new_t += length

    os.makedirs(a.audio, exist_ok=True)
    with open(os.path.join(a.audio, "edit.txt"), "w") as f:
        f.write("\n".join(out_rows) + "\n")
    json.dump(timing, open(os.path.join(a.audio, "timing.json"), "w"), indent=0)

    # narration bed: delay each clip to its slot and mix
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
    filt = ""
    for i, (t, p) in enumerate(clips):
        cmd += ["-i", p]
        ms = int(t * 1000)
        filt += f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[c{i}];"
    filt += "".join(f"[c{i}]" for i in range(len(clips)))
    filt += f"amix=inputs={len(clips)}:normalize=0:duration=longest,apad=whole_dur={new_t:.3f}[o]"
    cmd += ["-filter_complex", filt, "-map", "[o]", "-t", f"{new_t:.3f}",
            os.path.join(a.audio, "narration.wav")]
    subprocess.check_call(cmd)

    if a.sfx_in:
        out = []
        for l in open(a.sfx_in):
            p = l.split()
            if not p:
                continue
            t = float(p[0])
            for shot, (s, e) in old_starts.items():
                if s <= t < e:
                    p[0] = f"{new_starts[shot] + (t - s):.2f}"
                    break
            out.append(" ".join(p))
        open(os.path.join(a.audio, "sfx.txt"), "w").write("\n".join(out) + "\n")

    print(f"{len(clips)} clips, cut {old_t:.2f}s -> {new_t:.2f}s")


if __name__ == "__main__":
    main()
