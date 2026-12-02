"""Compose word screens (art + text) for a batch.

Usage (from the repo root):  python generator/render.py generator/data/batch_01.json batches/batch_01 [word ...]
Needs: pip install pillow numpy matplotlib
"""
import hashlib, json, os, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import art

W, H, AH = 1404, 1872, art.AH
M = 120
FONT = str(Path(__file__).parent / "fonts" / "EBGaramond[wght].ttf")
FONT_I = str(Path(__file__).parent / "fonts" / "EBGaramond-Italic[wght].ttf")


def font(path, size, weight=b"Regular"):
    f = ImageFont.truetype(path, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def greedy(dr, para, f, width):
    lines, cur = [], ""
    for w in para.split():
        t = (cur + " " + w).strip()
        if dr.textlength(t, font=f) <= width or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    return lines + [cur]


def wrap(dr, text, f, width):
    """Wrap each paragraph, then balance line lengths so no word is left stranded."""
    out = []
    for para in text.split("\n"):
        lines = greedy(dr, para, f, width)
        n, lo, hi = len(lines), width * 0.45, width
        if n > 1:
            for _ in range(16):
                mid = (lo + hi) / 2
                trial = greedy(dr, para, f, mid)
                if len(trial) <= n: lines, hi = trial, mid
                else: lo = mid
        out += lines
    return out


def spaced(dr, xy, text, f, fill, tracking):
    x, y = xy
    for ch in text:
        dr.text((x, y), ch, font=f, fill=fill)
        x += dr.textlength(ch, font=f) + tracking


def layout(dr, d, def_size, q_size, draw=True):
    """Lay out the text block; returns bottom y. Draws only if draw=True."""
    tw = W - 2 * M
    y = AH + 52
    if draw:
        spaced(dr, (M, y), f"NO. {d['no']:03d}", font(FONT, 30, b"Medium"), 80, 6)
    y += 48
    size = 150
    while dr.textlength(d["word"], font=font(FONT, size, b"SemiBold")) > tw and size > 90:
        size -= 6
    big = font(FONT, size, b"SemiBold")
    bb = dr.textbbox((M - 4, y), d["word"], font=big)
    pron = font(FONT_I, 44)
    ptxt = f"{d['pron']}  ·  {d['pos']}"
    inline = bb[2] + 36 + dr.textlength(ptxt, font=pron) <= W - M
    if draw:
        dr.text((M - 4, y), d["word"], font=big, fill=0)
    if inline:
        if draw:
            dr.text((bb[2] + 36, bb[1] + (bb[3] - bb[1]) * 0.30), ptxt, font=pron, fill=60)
        y = bb[3] + 30
    else:
        y = bb[3] + 18
        if draw:
            dr.text((M, y), ptxt, font=pron, fill=60)
        y += 70
    body = font(FONT, def_size)
    for ln in wrap(dr, d["definition"], body, tw):
        if draw: dr.text((M, y), ln, font=body, fill=0)
        y += int(def_size * 1.3)
    y += 34
    if draw: dr.line([(M, y), (M + 90, y)], fill=120, width=3)
    y += 34
    q = font(FONT_I, q_size)
    for ln in wrap(dr, d["quote"], q, tw):
        if draw: dr.text((M, y), ln, font=q, fill=25)
        y += int(q_size * 1.34)
    y += 12
    src = font(FONT, 30)
    if draw: dr.text((M, y), d["source"], font=src, fill=90)
    return y + 40


def compose(d, out_path):
    img = Image.new("L", (W, H), 255)
    rng = np.random.default_rng(1000 + d["no"])
    img.paste(art.ART[d["word"]](rng), (0, 0))
    dr = ImageDraw.Draw(img)
    dr.line([(0, AH), (W, AH)], fill=0, width=4)
    for def_size, q_size in ((52, 44), (50, 42), (48, 40), (46, 38), (44, 36)):
        bottom = layout(dr, d, def_size, q_size, draw=False)
        if bottom <= H - 40:
            break
    layout(dr, d, def_size, q_size, draw=True)
    img.save(out_path, optimize=True)
    return bottom, def_size, q_size


if __name__ == "__main__":
    data = json.load(open(sys.argv[1]))
    outdir = sys.argv[2]
    only = set(sys.argv[3:])
    os.makedirs(outdir, exist_ok=True)
    manifest = []
    for d in data:
        fn = f"{d['no']:03d}-{d['word']}.png"
        p = os.path.join(outdir, fn)
        if not only or d["word"] in only:
            bottom, ds, qs = compose(d, p)
            flag = "  <-- OVERFLOW" if bottom > H - 40 else ""
            print(f"{fn:28s} bottom={bottom} def={ds} quote={qs}{flag}")
        if os.path.exists(p):
            manifest.append({"no": d["no"], "word": d["word"], "file": fn,
                             "sha256": hashlib.sha256(open(p, "rb").read()).hexdigest()})
    json.dump({"batch": os.path.basename(outdir.rstrip("/")), "count": len(manifest), "screens": manifest},
              open(os.path.join(outdir, "manifest.json"), "w"), indent=1)
    # sha256sum format, which the tablet checks with `sha256sum -c`
    with open(os.path.join(outdir, "manifest.txt"), "w") as f:
        for m in manifest:
            f.write(f"{m['sha256']}  {m['file']}\n")
