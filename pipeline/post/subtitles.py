"""Word-by-word captions (bold yellow, dark outline) from narration timing.

Input: the JSON that ElevenLabs text-to-speech "with timestamps" returns
  {"alignment": {"characters": [...], "character_start_times_seconds": [...],
                 "character_end_times_seconds": [...]}}
or a simple list of words: [{"word": "In", "start": 0.12, "end": 0.30}, ...]
(e.g. from ElevenLabs speech-to-text word timestamps).

Output: an .ass subtitle file for ffmpeg's `subtitles=` filter.

  python subtitles.py narration_timing.json captions.ass [--words-per-card 1] [--y 1400]

Style defaults match the brief: bold yellow, thick dark outline, one word (or short
phrase) at a time, placed above the platform UI. 1080x1920 canvas: Reels/TikTok
cover roughly the bottom 400 px and right 150 px with UI, so the default baseline is
y=1400 (about 73% down, clear of insert text and platform UI), centred.
"""
import argparse
import json


def words_from_alignment(al):
    chars = al["characters"]
    st = al["character_start_times_seconds"]
    en = al["character_end_times_seconds"]
    words, cur, t0 = [], "", None
    for c, a, b in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append({"word": cur, "start": t0, "end": last})
            cur, t0 = "", None
            continue
        if t0 is None:
            t0 = a
        cur += c
        last = b
    if cur:
        words.append({"word": cur, "start": t0, "end": last})
    return words


def load_words(path):
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, list):
        return data
    if "alignment" in data:
        return words_from_alignment(data["alignment"])
    if "words" in data:  # speech-to-text style
        return [{"word": w["text"], "start": w["start"], "end": w["end"]}
                for w in data["words"] if w.get("type", "word") == "word"]
    raise ValueError("unrecognised timing JSON")


def ts(sec):
    h, rem = divmod(max(sec, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Word,{font},{size},&H0000E6FF,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,{outline},3,5,60,160,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def build(words, per_card=1, y=1400, font="Montserrat Black", size=130, outline=10, emphasis=()):
    out = [HEADER.format(font=font, size=size, outline=outline)]
    cards = [words[i:i + per_card] for i in range(0, len(words), per_card)]
    for i, card in enumerate(cards):
        start = card[0]["start"]
        # hold each card until the next one starts (no flicker between words)
        end = cards[i + 1][0]["start"] if i + 1 < len(cards) else card[-1]["end"] + 0.4
        txt = " ".join(w["word"] for w in card).strip()
        clean = txt.strip(".,!?;:\"'").lower()
        pop = r"{\fscx112\fscy112\t(0,90,\fscx100\fscy100)}"     # quick scale pop on each word
        colour = r"{\c&H0000E6FF&}"                                  # yellow (BGR)
        if clean in emphasis:
            colour = r"{\c&H003030FF&}"                              # red for key words
        out.append(f"Dialogue: 0,{ts(start)},{ts(end)},Word,,0,0,0,,{{\\pos(540,{y})}}{pop}{colour}{txt}\n")
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("timing")
    ap.add_argument("out")
    ap.add_argument("--words-per-card", type=int, default=1)
    ap.add_argument("--y", type=int, default=1400)
    ap.add_argument("--font", default="Montserrat Black")
    ap.add_argument("--size", type=int, default=130)
    ap.add_argument("--emphasis", default="", help="comma list of words to colour red")
    a = ap.parse_args()
    words = load_words(a.timing)
    emph = tuple(w.strip().lower() for w in a.emphasis.split(",") if w.strip())
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(build(words, a.words_per_card, a.y, a.font, a.size, emphasis=emph))
    print(f"{len(words)} words -> {a.out}")


if __name__ == "__main__":
    main()
