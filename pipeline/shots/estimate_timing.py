"""Placeholder caption timing for a silent cut: spread each shot's narration across the shot.

  python pipeline/shots/estimate_timing.py pipeline/shots/pilot_ep01.json pipeline/shots/ep01_vo.json out/timing.json [step]
Words get time in proportion to their length, with a short lead-in and tail per shot.
Replace with real ElevenLabs timestamps once the narration is recorded.
"""
import json
import sys

spec, vo, out = sys.argv[1:4]
step = int(sys.argv[4]) if len(sys.argv) > 4 else 1   # match render_shot.py --step: N-th frames, played back at 30/step fps
shots = json.load(open(spec))["shots"]
lines = json.load(open(vo))
words, t = [], 0.0
for s in shots:
    dur = -(-s["frames"] // step) * step / 30.0       # a --step 2 render of 105 frames holds 53 images
    ws = lines.get(s["id"], "").split()
    if ws:
        a, b = t + 0.15, t + dur - 0.2
        weights = [len(w) + 2 for w in ws]
        k = (b - a) / sum(weights)
        x = a
        for w, wt in zip(ws, weights):
            words.append({"word": w, "start": round(x, 3), "end": round(x + wt * k, 3)})
            x += wt * k
    t += dur
json.dump(words, open(out, "w"), indent=0)
print(len(words), "words over", round(t, 1), "s")
