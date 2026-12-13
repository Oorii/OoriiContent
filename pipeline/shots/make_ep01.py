"""Generate pilot_ep01.json, the full 32-shot list for EP01 "The Bell That Makes Us Forget".

Kept as code so positions that depend on the terrain (ground height) and the tower are computed,
not typed by hand. Run:  python pipeline/shots/make_ep01.py
Frame counts follow the production spec (2.8 words/s estimate); they get re-timed to the real
narration before a final render.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def gh(x, y):  # same as ook.ground_height near the village centre (r < 22)
    r = math.hypot(x, y)
    return 2.2 * math.exp(-(r / 14) ** 2) + (0 if r < 40 else (r - 40) * 0.35)


T = gh(0, 0) - 0.2           # tower root
SKIN_WARM = [1.0, 0.82, 0.62]
COOL = [0.7, 0.85, 1.0]
CANDLE = [1.0, 0.68, 0.4]


def V(x, y, dz=0.0):
    return [x, y, round(gh(x, y) + dz, 3)]


def cam(preset, frm, to=None, target=(0, 0, 0), target_to=None, lens=35, fstop=None, track=None):
    c = {"preset": preset, "from": list(frm), "target": list(target), "lens": lens}
    if to:
        c["to"] = list(to)
    if target_to:
        c["target_to"] = list(target_to)
    if fstop:
        c["fstop"] = fstop
    if track:
        c["track"] = track
    return c


def insert(sid, beat, frames, props, camera, lights=None):
    return {"id": sid, "beat": beat, "frames": frames, "env": "table", "light": "interior",
            "point_lights": lights or [{"name": "candle", "at": [0.6, -0.6, 1.0], "color": CANDLE, "energy": 110}],
            "props": props, "camera": camera}


S01_FROM, S01_TO = [6, -34, 6], [10, -46, 26]
shots = []

# ---- act 1: the rule ---------------------------------------------------------------
shots.append({"id": "S01", "beat": "N1 hook: everyone forgets at 7 AM", "frames": 108, "env": "village", "light": "dawn",
              "characters": [{"id": "tomas", "at": [9, -10], "facing": 20, "action": {"type": "walk", "to": [6, -6], "start": 1, "end": 60}},
                             {"id": "mira", "at": [3, -5.5], "facing": 0, "action": {"type": "idle"}}],
              "events": [{"type": "clock", "time": "7:00"}, {"type": "bell_ring", "frame": 30, "swings": 3},
                         {"type": "shockwave", "frame": 36, "until": 100}, {"type": "face", "char": "mira", "frame": 50, "face": "surprised"}],
              "camera": cam("crane_up", S01_FROM, S01_TO, (0, 0, 9), (0, 0, 7), 24)})
shots.append({"id": "S02", "beat": "N2a: every morning the bell rings", "frames": 54, "env": "village", "light": "dawn",
              "events": [{"type": "bell_ring", "frame": 1, "swings": 3}],
              "camera": cam("push_in", [-1.2, -15.5, 3.0], [-1.0, -14.0, 3.5], (0, 0, 16.2), lens=30)})
shots.append({"id": "S03", "beat": "N2b: and yesterday is gone", "frames": 45, "env": "village", "light": "dawn",
              "origin": {"object": "house02"},
              "characters": [{"id": "tomas", "at": [0, -2.2, 0.1], "facing": 0, "action": {"type": "idle"}}],
              "events": [{"type": "face", "char": "tomas", "frame": 16, "face": "surprised"}],
              "point_lights": [{"name": "key", "at": [1.6, -5.0, 3.6], "color": SKIN_WARM, "energy": 260}],
              "camera": cam("push_in", [0.6, -5.9, 2.5], [0.4, -4.9, 2.4], (0, -2.2, 2.25), lens=50, fstop=2.8)})
shots.append(insert("S04", "N3: one rule. Write everything down.", 75,
                    [{"type": "notebook", "name": "nb_rule", "at": [0, 0, 0.2], "rot": [-90, 0, 0], "scale": 2.0, "text": "WRITE\nEVERYTHING\nDOWN."},
                     {"type": "hand", "at": [1.0, -1.4, 0.32], "move_to": [0.42, -0.42, 0.3], "move_frames": [1, 28]}],
                    cam("push_in", [0, -0.3, 2.9], [0, -0.15, 2.0], (0, 0, 0.2), lens=40, fstop=2.8)))
shots.append({"id": "S05", "beat": "N4a: the baker wakes up to a note", "frames": 84, "env": "bakery", "light": "interior",
              "characters": [{"id": "tomas", "at": [-2.55, -0.6, 0], "facing": -90, "action": {"type": "idle", "head_pitch": -0.05}}],
              "events": [{"type": "face", "char": "tomas", "frame": 45, "face": "surprised"}],
              "camera": cam("static", [-0.5, -2.7, 2.1], target=(-3.2, -0.6, 1.9), lens=40)})
shots.append({"id": "S06", "beat": "N4b: you're a baker. The oven is hot.", "frames": 87, "env": "bakery", "light": "interior",
              "characters": [{"id": "tomas", "at": [1.3, -0.3, 0], "facing": 90, "action": {"type": "reach", "height": -1.35, "start": 1, "end": 40}}],
              "events": [{"type": "face", "char": "tomas", "frame": 40, "face": "worried"}],
              "camera": cam("push_in", [3.0, -2.6, 2.0], [2.6, -1.8, 1.95], (1.4, -0.2, 1.85), lens=40)})
shots.append({"id": "S07", "beat": "N5: the Hales read the same page every morning", "frames": 162, "env": "kitchen", "light": "interior",
              "characters": [{"id": "hale_m", "at": [-0.6, -0.7, 0], "facing": 8, "action": {"type": "read"}},
                             {"id": "hale_f", "at": [0.6, -0.7, 0], "facing": -8, "action": {"type": "read"}}],
              "events": [{"type": "face", "char": "hale_m", "frame": 95, "face": "happy"}, {"type": "face", "char": "hale_f", "frame": 105, "face": "happy"}],
              "camera": cam("dolly", [-1.0, -5.4, 2.0], [0.8, -5.4, 2.0], (0, -0.7, 1.9), lens=35)})
# ---- act 2: the bell-keeper ---------------------------------------------------------
shots.append({"id": "S08", "beat": "N6a: and me? I'm the bell-keeper", "frames": 87, "env": "village", "light": "dawn",
              "characters": [{"id": "mira", "at": [-1.0, -11.5], "face": "determined", "action": {"type": "walk", "to": [-0.1, -4.6], "start": 1, "end": 87}}],
              "camera": cam("push_in", V(-1.4, -14.8, 0.7), V(-1.2, -13.4, 0.8), (0, -4.0, T + 3.0), lens=28)})
shots.append({"id": "S09", "beat": "N6b: ring at 7. Every day. No matter what.", "frames": 105, "env": "village", "light": "dawn",
              "point_lights": [{"name": "key", "at": [1.2, -5.5, T + 4.5], "color": SKIN_WARM, "energy": 150}],
              "camera": cam("push_in", [0.35, -6.3, T + 3.3], [0.2, -4.7, T + 3.4], (0, -3.12, T + 3.4), lens=50)})
shots.append({"id": "S10", "beat": "N7: every morning I climb the tower and ring it", "frames": 96, "env": "stairwell", "light": "interior",
              "characters": [{"id": "mira", "at": [1.45, 0, 0.06], "action": {"type": "stairs", "steps": [0, 30], "speed": "run"}}],
              "camera": cam("crane_up", [1.85, -1.85, 1.0], [1.85, -1.85, 8.0], (1.45, 0, 1.8), (-0.56, -1.34, 9.0), lens=24, track="mira")})
shots.append({"id": "S11", "beat": "N8a: after I rang it, I opened my notebook", "frames": 99, "env": "village", "light": "dawn", "origin": "belfry",
              "characters": [{"id": "mira", "at": [1.0, -1.7, 0], "facing": -20, "action": {"type": "sit", "head_pitch": 0.15}}],
              "point_lights": [{"name": "key", "at": [-0.4, -3.6, 2.4], "color": SKIN_WARM, "energy": 160}],
              "camera": cam("static", [-0.5, -5.6, 1.4], target=(0.7, -1.4, 0.8), lens=35)})
shots.append({"id": "S12", "beat": "N8b: a page I don't remember writing", "frames": 108, "env": "village", "light": "dawn", "origin": "belfry",
              "characters": [{"id": "mira", "at": [1.0, -1.7, 0], "facing": -20, "action": {"type": "sit", "head_pitch": 0.1}}],
              "events": [{"type": "face", "char": "mira", "frame": 45, "face": "worried"}, {"type": "face", "char": "mira", "frame": 82, "face": "scared"}],
              "point_lights": [{"name": "key", "at": [0.2, -3.8, 1.9], "color": SKIN_WARM, "energy": 120},
                               {"name": "rim", "at": [2.0, 0.2, 1.8], "color": COOL, "energy": 120}],
              "camera": cam("push_in", [0.15, -4.6, 1.3], [0.5, -3.7, 1.22], (1.0, -1.75, 1.12), lens=50, fstop=2.0)})
shots.append(insert("S13", "N9: my handwriting. NEVER RING THE BELL.", 87,
                    [{"type": "notebook", "name": "nb_insert", "at": [0, 0, 0.2], "rot": [-90, 0, 0], "scale": 2.0, "text": "NEVER\nRING\nTHE BELL"}],
                    cam("push_in", [0, -0.25, 2.6], [0, -0.15, 1.7], (0, 0, 0.2), lens=40, fstop=2.8)))
shots.append({"id": "S14", "beat": "N10: I read it at 7:01 (clue)", "frames": 75, "env": "village", "light": "dawn",
              "events": [{"type": "clock", "time": "7:01"}],
              "camera": cam("static", [0.5, -8.0, T + 9.4], target=(0, -3.02, T + 9.6), lens=85)})
shots.append(insert("S15", "N11: underneath: look under the bell", 48,
                    [{"type": "page", "name": "pg_under", "at": [0, 0, 0.05], "size": [1.0, 1.4], "text_size": 0.085,
                      "text": "NEVER RING THE BELL.\n\n\n\nlook under the bell."}],
                    cam("static", [0, -0.8, 2.6], target=(0, 0.25, 0.05), target_to=(0, -0.3, 0.05), lens=35, fstop=2.8)))
shots.append({"id": "S16", "beat": "N12a: under the bell there was a hatch", "frames": 66, "env": "village", "light": "dawn", "origin": "belfry",
              "characters": [{"id": "mira", "at": [1.9, -1.9, 0], "face": "determined", "action": {"type": "walk", "to": [1.05, -1.05, 0], "start": 1, "end": 40}}],
              "point_lights": [{"name": "key", "at": [0.6, -3.4, 1.4], "color": SKIN_WARM, "energy": 140}],
              "camera": cam("static", [2.0, -4.9, 0.4], target=(0.6, -0.6, 0.55), lens=24)})
shots.append({"id": "S17", "beat": "N12b: under the hatch...", "frames": 63, "env": "archive", "light": "interior",
              "characters": [{"id": "mira", "at": [1.4, -1.9, 0], "facing": 160, "action": {"type": "idle"}}],
              "camera": cam("crane_down", [1.6, -1.0, 3.2], [0.6, -3.1, 1.8], (1.4, -1.0, 0.5), (0.2, 1.0, 1.3), lens=24)})
shots.append({"id": "S18", "beat": "N13: thousands of notebooks", "frames": 87, "env": "archive", "light": "interior",
              "characters": [{"id": "mira", "at": [-2.4, 1.85, 0], "face": "surprised", "action": {"type": "walk", "to": [1.4, 1.85, 0]}}],
              "camera": cam("dolly", [-2.6, -1.4, 1.6], [1.2, -1.4, 1.6], (-2.4, 2.4, 1.4), (1.4, 2.4, 1.4), lens=35)})
# ---- act 3: the secret (flashbacks graded in post: 'fb' in edit.txt) ------------------
shots.append(insert("S19a", "N14a: the first page", 72,
                    [{"type": "page", "name": "pg_day1", "at": [0, 0, 0.05], "size": [1.0, 1.4], "text_size": 0.085,
                      "text": "DAY 1.\n1966\n\nA COMET WILL\nHIT US IN\n52 YEARS."}],
                    cam("push_in", [0, -0.35, 2.2], [0, -0.2, 1.6], (0, 0, 0.05), lens=40, fstop=2.8)))
shots.append({"id": "S19b", "beat": "N14b: nothing can stop it (flashback)", "frames": 78, "env": "village", "light": "night", "seed": 5,
              "props": [{"type": "comet", "at": [4, 80, 52], "scale": 4}],
              "camera": cam("static", [7, -30, 5], target=(1, 10, 20), lens=24)})
crowd = [{"seed": i, "at": [0.2 + (i // 4) * 1.4 + (0.5 if i % 2 else 0), -5.2 - (i % 4) * 1.2], "facing": 90,
          "face": "sad", "action": {"type": "look_up", "start": 1, "end": 20}} for i in range(12)]
shots.append({"id": "S20", "beat": "N15a: people stopped working, stopped laughing (flashback)", "frames": 117,
              "env": "village", "light": "night", "crowd": crowd,
              "props": [{"type": "comet", "at": [80, -10, 45], "scale": 5}],
              "point_lights": [{"name": "moon", "at": [-3, -12, T + 6], "color": COOL, "energy": 700, "radius": 2}],
              "camera": cam("push_in", V(-3.6, -9.6, 1.6), V(-3.0, -9.2, 1.7), (6, -7, T + 4.5), lens=20)})
pullers = [{"seed": 20 + i, "at": [6 + (i % 2) * 1.2 - 0.6, -10 - (i // 2) * 1.3], "facing": 180,
            "action": {"type": "reach", "height": -1.2}} for i in range(6)]
shots.append({"id": "S21", "beat": "N15b: so they built a bell (flashback)", "frames": 120, "env": "village", "light": "day",
              "crowd": pullers, "props": [{"type": "hoist", "at": V(6.5, -4.5), "bell_z": [1.2, 7.5]}],
              "camera": cam("crane_up", V(13, -16, 1.5), V(14, -18, 8), (6.5, -4.5, T + 3), (6.5, -4.5, T + 7), lens=24)})
shots.append(insert("S22", "N16: I kept reading. Year after year.", 138,
                    [{"type": "page", "name": "pg71", "at": [0, 0, 0.05], "size": [1.0, 1.4], "text_size": 0.1, "text": "1971\n\nSTILL\nCOMING.", "show": [1, 46]},
                     {"type": "page", "name": "pg94", "at": [0, 0, 0.051], "rot_z": 4, "size": [1.0, 1.4], "text_size": 0.1, "text": "1994\n\n24 YEARS\nLEFT.", "show": [47, 92]},
                     {"type": "page", "name": "pg17", "at": [0, 0, 0.052], "rot_z": -3, "size": [1.0, 1.4], "text_size": 0.1, "text": "2017\n\nONE YEAR\nLEFT.", "show": [93, 138]}],
                    cam("static", [0, -0.3, 1.9], target=(0, 0, 0.05), lens=40, fstop=2.8)))
shots.append(insert("S23", "N17: THE COMET MISSED.", 57,
                    [{"type": "page", "name": "pg_missed", "at": [0, 0, 0.05], "size": [1.0, 1.4], "text_size": 0.2, "text": "2018\n\nTHE\nCOMET\nMISSED."}],
                    cam("push_in", [0, -0.3, 2.0], [0, -0.25, 1.8], (0, 0, 0.05), lens=40)))
shots.append(insert("S24", "N18: she wrote it so hard the pen tore the paper", 108,
                    [{"type": "page", "name": "pg_torn", "at": [0, 0, 0.05], "size": [1.0, 1.4], "text_size": 0.15, "torn": True, "text": "2018\n\nTHE\nCOMET\nMISSED."}],
                    cam("push_in", [0.15, -0.45, 1.7], [0.1, -0.3, 1.35], (0.05, -0.1, 0.05), lens=45, fstop=2.8)))
shots.append({"id": "S25", "beat": "N19a: next morning she climbed the tower and rang (flashback)", "frames": 132, "env": "stairwell", "light": "interior",
              "characters": [{"id": "odile", "at": [1.45, 0, 0.06], "action": {"type": "stairs", "steps": [0, 30], "speed": "walk"}}],
              "camera": cam("crane_up", [1.85, -1.85, 1.0], [1.85, -1.85, 8.0], (1.45, 0, 1.8), (-0.56, -1.34, 9.0), lens=24, track="odile")})
shots.append({"id": "S26", "beat": "N19b: she always read her notebook after seven (flashback)", "frames": 147, "env": "village", "light": "dawn", "origin": "belfry",
              "characters": [{"id": "odile", "at": [1.0, -1.7, 0], "facing": -20, "action": {"type": "read"}}],
              "events": [{"type": "face", "char": "odile", "frame": 70, "face": "happy"}],
              "point_lights": [{"name": "key", "at": [0.0, -4.0, 2.6], "color": SKIN_WARM, "energy": 160}],
              "camera": cam("push_in", [0.1, -5.2, 2.15], [0.55, -4.1, 2.1], (1.0, -1.75, 2.0), lens=50, fstop=2.4)})
shots.append({"id": "S27", "beat": "N20: eight years of forgetting for nothing", "frames": 102, "env": "archive", "light": "interior",
              "characters": [{"id": "mira", "at": [-1.25, -0.25, 0], "facing": 0, "face": "sad", "action": {"type": "idle", "head_pitch": 0.1}}],
              "events": [{"type": "face", "char": "mira", "frame": 58, "face": "determined"}],
              "point_lights": [{"name": "key", "at": [-0.4, -2.2, 2.0], "color": CANDLE, "energy": 90}],
              "camera": cam("push_in", [-0.9, -3.5, 1.75], [-1.1, -2.5, 1.72], (-1.25, -0.25, 1.68), lens=50, fstop=2.0)})
# ---- act 4: the plan ------------------------------------------------------------------
rope_note = {"type": "note", "name": "rope_note", "at": [0.55, -0.06, 1.35], "rot": [90, 0, 0], "size": [0.32, 0.4],
             "text_size": 0.045, "text": "THE COMET\nMISSED.\n\nREAD THIS\nFIRST."}
shots.append({"id": "S28", "beat": "N21: I tied the page to the bell rope", "frames": 183, "env": "village", "light": "night", "origin": "belfry",
              "characters": [{"id": "mira", "at": [1.35, -0.25, 0], "facing": -90, "face": "determined", "action": {"type": "reach", "height": -1.5}}],
              "props": [rope_note],
              "point_lights": [{"name": "lantern", "at": [1.8, -1.6, 1.0], "color": CANDLE, "energy": 120}],
              "camera": cam("static", [0.9, -5.3, 1.6], target=(0.9, -0.3, 1.3), lens=35)})
shots.append({"id": "S29", "beat": "N22: at 6:59, I found it. My handwriting.", "frames": 96, "env": "village", "light": "dawn", "origin": "belfry",
              "characters": [{"id": "mira", "at": [1.35, -0.25, 0], "facing": -90, "action": {"type": "reach", "height": -1.5}}],
              "props": [rope_note],
              "events": [{"type": "face", "char": "mira", "frame": 40, "face": "surprised"}],
              "point_lights": [{"name": "key", "at": [0.6, -2.8, 2.0], "color": SKIN_WARM, "energy": 120}],
              "camera": cam("push_in", [-0.2, -3.0, 1.75], [0.1, -2.2, 1.7], (0.95, -0.2, 1.55), lens=40, fstop=2.4)})
shots.append({"id": "S30", "beat": "N23: seven o'clock came. The bell stayed silent.", "frames": 105, "env": "village", "light": "sunrise",
              "events": [{"type": "clock", "time": "7:00"}],
              "camera": cam("static", S01_FROM, target=(0, 0, 9), lens=24)})
hz = gh(0, -4.4)
shots.append({"id": "S31", "beat": "N24: my grandmother said my name", "frames": 129, "env": "village", "light": "sunrise",
              "characters": [{"id": "mira", "at": [-0.45, -4.5], "facing": 90, "face": "neutral", "action": {"type": "hug", "start": 70, "end": 129}},
                             {"id": "odile", "at": [0.5, -4.4], "facing": -90, "face": "neutral", "action": {"type": "hug", "start": 75, "end": 129}}],
              "events": [{"type": "talk", "char": "odile", "frame": 18, "until": 40, "face": "happy"},
                         {"type": "face", "char": "mira", "frame": 30, "face": "surprised"}, {"type": "face", "char": "mira", "frame": 60, "face": "happy"}],
              "point_lights": [{"name": "key", "at": [-1.5, -8.0, hz + 3.5], "color": SKIN_WARM, "energy": 300}],
              "camera": cam("push_in", [0.2, -9.6, hz + 2.0], [0.1, -8.1, hz + 1.95], (0, -4.45, hz + 1.85), lens=35, fstop=2.8)})
walkers = [{"seed": 40 + i, "at": [math.cos(a) * 11.5, math.sin(a) * 11.5], "action": {"type": "walk", "to": [math.cos(a) * 7.5, math.sin(a) * 7.5]}}
           for i, a in enumerate([math.radians(d) for d in (-150, -125, -105, -75, -55, -30)])]
shots.append({"id": "S32", "beat": "end: villagers come outside (loops to S01)", "frames": 60, "env": "village", "light": "sunrise",
              "crowd": walkers,
              "camera": cam("crane_up", S01_TO, S01_FROM, (0, 0, 7), (0, 0, 9), 24)})

FLASHBACK = {"S19b", "S20", "S21", "S25", "S26"}
spec = {"episode": "EP01", "bible": "../continuity/pilot_bible.json",
        "_doc": "Full pilot, 32 shots (S19 split in two). Generated by make_ep01.py; edit that, not this file.",
        "flashback": sorted(FLASHBACK), "shots": shots}
with open(os.path.join(HERE, "pilot_ep01.json"), "w") as fh:
    json.dump(spec, fh, indent=1)
print(len(shots), "shots,", sum(s["frames"] for s in shots), "frames,", round(sum(s["frames"] for s in shots) / 30, 1), "s")
