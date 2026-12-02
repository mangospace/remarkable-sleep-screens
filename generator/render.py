"""Compose word screens (art + text) for a batch, for one tablet model.

Usage (from the repo root):
  python generator/render.py --device paperpro generator/data/batch_01.json batches/paperpro/batch_01 [word ...]
  python generator/render.py --device rm2      generator/data/batch_01.json batches/rm2/batch_01

Needs: pip install pillow numpy matplotlib
"""
import argparse, hashlib, json, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import art

# Screen size and colour per model. Both share the same 3:4 proportions, so one design scales to both.
DEVICES = {
    "rm2":      {"size": (1404, 1872), "color": False},   # reMarkable 2: greyscale
    "paperpro": {"size": (1620, 2160), "color": True},    # reMarkable Paper Pro: colour
}
DESIGN_W = 1404                                           # layout numbers below are in reMarkable 2 pixels
FONTS = Path(__file__).parent / "fonts"
FONT, FONT_I = str(FONTS / "EBGaramond[wght].ttf"), str(FONTS / "EBGaramond-Italic[wght].ttf")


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


class Layout:
    def __init__(self, W, H, color, accent):
        self.W, self.H, self.k, self.color, self.accent = W, H, W / DESIGN_W, color, accent

    def s(self, v):                      # design pixels -> device pixels
        return int(round(v * self.k))

    def g(self, v):                      # grey value in the image's colour mode
        return (v, v, v) if self.color else v

    def spaced(self, dr, xy, text, f, fill, tracking):
        x, y = xy
        for ch in text:
            dr.text((x, y), ch, font=f, fill=fill)
            x += dr.textlength(ch, font=f) + tracking

    def text_block(self, dr, d, def_size, q_size, top, draw=True):
        s, g = self.s, self.g
        M = s(120); tw = self.W - 2 * M
        y = top + s(52)
        if draw:
            self.spaced(dr, (M, y), f"NO. {d['no']:03d}", font(FONT, s(30), b"Medium"), g(80), s(6))
        y += s(48)
        size = s(150)
        while dr.textlength(d["word"], font=font(FONT, size, b"SemiBold")) > tw and size > s(90):
            size -= s(6)
        big = font(FONT, size, b"SemiBold")
        bb = dr.textbbox((M - s(4), y), d["word"], font=big)
        pron = font(FONT_I, s(44))
        ptxt = f"{d['pron']}  ·  {d['pos']}"
        inline = bb[2] + s(36) + dr.textlength(ptxt, font=pron) <= self.W - M
        if draw:
            dr.text((M - s(4), y), d["word"], font=big, fill=g(0))
        if inline:
            if draw:
                dr.text((bb[2] + s(36), bb[1] + (bb[3] - bb[1]) * 0.30), ptxt, font=pron, fill=g(60))
            y = bb[3] + s(30)
        else:
            y = bb[3] + s(18)
            if draw:
                dr.text((M, y), ptxt, font=pron, fill=g(60))
            y += s(70)
        body = font(FONT, s(def_size))
        for ln in wrap(dr, d["definition"], body, tw):
            if draw: dr.text((M, y), ln, font=body, fill=g(0))
            y += s(def_size * 1.3)
        y += s(34)
        if draw:
            dr.line([(M, y), (M + s(90), y)], fill=self.accent if self.color else 120, width=s(4) if self.color else s(3))
        y += s(34)
        q = font(FONT_I, s(q_size))
        for ln in wrap(dr, d["quote"], q, tw):
            if draw: dr.text((M, y), ln, font=q, fill=g(25))
            y += s(q_size * 1.34)
        y += s(12)
        if draw: dr.text((M, y), d["source"], font=font(FONT, s(30)), fill=g(90))
        return y + s(40)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def compose(d, out_path, device):
    W, H = DEVICES[device]["size"]; color = DEVICES[device]["color"]
    accent = hex_rgb(d.get("accent", "#000000"))
    art_h = int(round(art.AH * W / DESIGN_W))
    art.OUT, art.COLOR, art.ACCENT = (W, art_h), color, accent
    L = Layout(W, H, color, accent)
    img = Image.new("RGB" if color else "L", (W, H), L.g(255))
    img.paste(art.ART[d["word"]](np.random.default_rng(1000 + d["no"])), (0, 0))
    dr = ImageDraw.Draw(img)
    dr.line([(0, art_h), (W, art_h)], fill=L.g(0), width=L.s(4))
    for def_size, q_size in ((52, 44), (50, 42), (48, 40), (46, 38), (44, 36)):
        bottom = L.text_block(dr, d, def_size, q_size, art_h, draw=False)
        if bottom <= H - L.s(40):
            break
    L.text_block(dr, d, def_size, q_size, art_h, draw=True)
    img.save(out_path, optimize=True)
    return bottom, H


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", choices=DEVICES, default="paperpro")
    ap.add_argument("data"); ap.add_argument("outdir"); ap.add_argument("only", nargs="*")
    a = ap.parse_args()
    data = json.load(open(a.data))
    os.makedirs(a.outdir, exist_ok=True)
    manifest = []
    for d in data:
        fn = f"{d['no']:03d}-{d['word']}.png"
        p = os.path.join(a.outdir, fn)
        if not a.only or d["word"] in a.only:
            bottom, H = compose(d, p, a.device)
            print(f"{fn:28s} bottom={bottom}/{H}" + ("  <-- OVERFLOW" if bottom > H - 40 else ""))
        if os.path.exists(p):
            manifest.append({"no": d["no"], "word": d["word"], "file": fn,
                             "sha256": hashlib.sha256(open(p, "rb").read()).hexdigest()})
    json.dump({"batch": os.path.basename(a.outdir.rstrip("/")), "device": a.device, "count": len(manifest),
               "screens": manifest}, open(os.path.join(a.outdir, "manifest.json"), "w"), indent=1)
    with open(os.path.join(a.outdir, "manifest.txt"), "w") as f:      # checked on the tablet with `sha256sum -c`
        for m in manifest:
            f.write(f"{m['sha256']}  {m['file']}\n")
