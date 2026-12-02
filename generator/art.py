"""Generative e-ink art, one function per word. Each returns a grayscale PIL image of size (W, AH)."""
import io, math
import numpy as np
from PIL import Image, ImageDraw
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle

W, AH = 1404, 980       # design units: every piece is drawn in reMarkable 2 geometry...
S = 2                    # ...at twice that resolution...
OUT = (W, AH)            # ...then scaled to the device's art size (set by render.py)
COLOR = False            # colour devices (Paper Pro) get one accent colour per word
ACCENT = (0, 0, 0)


class Acc:
    """Marks an element that takes the word's accent colour (or `mono` grey on black-and-white screens)."""
    def __init__(self, mono=0):
        self.mono = mono


def acc(mono=0):
    return Acc(mono)


def col(v):
    if v is None:
        return None
    if isinstance(v, Acc):
        return tuple(ACCENT) if COLOR else v.mono
    if COLOR and not isinstance(v, tuple):
        v = int(v)
        return (v, v, v)
    return v


def mcol(mono=0.0):
    """Accent for matplotlib pieces."""
    return tuple(c / 255 for c in ACCENT) if COLOR else str(mono)


class Canvas:
    def __init__(self, bg=255):
        self.im = Image.new("RGB" if COLOR else "L", (W * S, AH * S), col(bg))
        self.d = ImageDraw.Draw(self.im)

    def line(self, pts, w=2.0, fill=0):
        pts = [(float(x) * S, float(y) * S) for x, y in pts]
        if len(pts) > 1:
            self.d.line(pts, fill=col(fill), width=max(1, round(w * S)), joint="curve")

    def circle(self, cx, cy, r, fill=None, outline=None, w=2.0):
        b = [(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S]
        self.d.ellipse(b, fill=col(fill), outline=col(outline), width=max(1, round(w * S)) if outline is not None else 0)

    def poly(self, pts, fill=None, outline=None, w=2.0):
        pts = [(float(x) * S, float(y) * S) for x, y in pts]
        self.d.polygon(pts, fill=col(fill))
        if outline is not None:
            self.line(pts_unscale(pts) + [pts_unscale(pts)[0]], w=w, fill=outline)

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, w=2.0):
        self.d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], fill=col(fill), outline=col(outline),
                         width=max(1, round(w * S)) if outline is not None else 0)

    def done(self):
        return self.im.resize(OUT, Image.LANCZOS)


def pts_unscale(pts):
    return [(x / S, y / S) for x, y in pts]


def smooth_noise(rng, n_terms=5, scale=1.0, base_freq=1.0):
    """1D smooth noise f(t) for t in [0,1] built from random sines."""
    fr = base_freq * (1 + np.arange(n_terms)) * rng.uniform(0.8, 1.3, n_terms)
    ph = rng.uniform(0, 2 * np.pi, n_terms)
    am = scale / (1 + np.arange(n_terms)) * rng.uniform(0.6, 1.0, n_terms)
    return lambda t: sum(a * np.sin(2 * np.pi * f * t + p) for a, f, p in zip(am, fr, ph))


def from_fig(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100 * S, facecolor="white")
    plt.close(fig)
    return Image.open(buf).convert("RGB" if COLOR else "L").resize(OUT, Image.LANCZOS)


def mpl_axes():
    fig = plt.figure(figsize=(W / 100, AH / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W); ax.set_ylim(AH, 0); ax.axis("off")
    return fig, ax


# ---------------------------------------------------------------- the pieces

def supplant(rng):
    fig = plt.figure(figsize=(W / 100, AH / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    xr, yr = 2.9, 2.9 * AH / W
    ax.set_xlim(-xr, xr); ax.set_ylim(-yr, yr); ax.axis("off")
    cx, cy, R = 0.55, -0.15, 0.78
    x = np.linspace(-xr, xr, 1600); y = np.linspace(-yr, yr, 1200)
    X, Y = np.meshgrid(x, y)
    dx, dy = X - cx, Y - cy
    r2 = dx ** 2 + dy ** 2
    psi = np.ma.masked_where(r2 < R ** 2, dy * (1 - R ** 2 / r2))
    ax.contour(X, Y, psi, levels=np.linspace(-2.6, 2.6, 47), colors="black", linewidths=1.5,
               negative_linestyles="solid")
    ax.add_patch(Circle((-0.75, 0.55), R, facecolor="white", edgecolor="none", alpha=0.72, zorder=3))
    ax.add_patch(Circle((-0.75, 0.55), R, fill=False, edgecolor="0.35", lw=2.2, ls=(0, (6, 5)), zorder=4))
    ax.add_patch(Circle((cx, cy), R, color=mcol(0), zorder=5))
    return from_fig(fig)


def halcyon(rng):
    c = Canvas()
    y0 = AH * 0.58
    c.circle(W / 2, y0 - 175, 112, fill=acc(0))
    c.line([(0, y0), (W, y0)], w=3)
    i = 0
    while True:
        y = y0 + 14 + (i ** 1.55) * 7
        if y > AH: break
        c.line([(0, y), (W, y)], w=1.6 + i * 0.05)
        half = 125 * (1 - i / 40) * rng.uniform(0.55, 1.0)
        if half > 6:
            off = rng.normal(0, 6)
            c.line([(W / 2 - half + off, y + 4), (W / 2 + half + off, y + 4)], w=5, fill=acc(0))
        i += 1
    return c.done()


def kerfuffle(rng):
    c = Canvas()
    for k in range(-AH, W, 26):
        c.line([(k, 0), (k + AH, AH)], w=1.6, fill=150)
    cx, cy, R = W * 0.5, AH * 0.5, 255
    c.circle(cx, cy, R + 70, fill=255)
    p = np.array([cx, cy]); th = rng.uniform(0, 2 * np.pi); pts = [tuple(p)]
    for _ in range(3300):
        th += rng.normal(0, 0.55)
        v = p - [cx, cy]
        if np.linalg.norm(v) > R:
            target = math.atan2(-v[1], -v[0])
            th += 0.35 * math.atan2(math.sin(target - th), math.cos(target - th))
        p = p + 7 * np.array([math.cos(th), math.sin(th)])
        pts.append(tuple(p))
    c.line(pts, w=2.6, fill=acc(0))
    for a in rng.uniform(0, 2 * np.pi, 4):
        r0 = R * 0.9
        seg = [(cx + (r0 + t) * math.cos(a + 0.002 * t), cy + (r0 + t) * math.sin(a + 0.002 * t)) for t in range(0, 150, 6)]
        c.line(seg, w=2.2, fill=acc(0))
    return c.done()


def ephemeral(rng):
    c = Canvas()
    cx, cy, r = W * 0.3, AH * 0.5, 235
    n = 11000
    ang = rng.uniform(0, 2 * np.pi, n); rad = r * np.sqrt(rng.uniform(0, 1, n))
    xs, ys = cx + rad * np.cos(ang), cy + rad * np.sin(ang)
    for x, y in zip(xs, ys):
        u = (x - (cx - r)) / (2 * r)
        t = min(1.0, max(0.0, (u - 0.42) / 0.58))
        if t > 0 and rng.uniform() < 0.8 * t ** 1.4:
            continue
        drift = t ** 2 * rng.uniform(0.2, 1.0) * W * 0.62
        x2 = x + drift
        y2 = y + rng.normal(0, 1) * t * 70 - drift * 0.12
        size = 4.6 * (1 - 0.8 * min(1, drift / (W * 0.62)))
        c.circle(x2, y2, max(1.0, size), fill=acc(0))
    return c.done()


def juxtapose(rng):
    c = Canvas()
    base = AH * 0.8; s = 430
    c.line([(W * 0.08, base), (W * 0.92, base)], w=3)
    c.circle(W * 0.31, base - s / 2, s / 2, fill=acc(0))
    x0, x1 = W * 0.69 - s / 2, W * 0.69 + s / 2
    y = base - s + 6
    while y < base:
        c.line([(x0, y), (x1, y)], w=3)
        y += 13
    c.rect(x0, base - s, x1, base, outline=0, w=3)
    return c.done()


def serendipitous(rng):
    c = Canvas()
    for _ in range(320):
        c.circle(rng.uniform(0, W), rng.uniform(0, AH), rng.uniform(1.2, 2.6), fill=150)
    xs = np.linspace(-20, W + 20, 700); t = (xs + 20) / (W + 40)
    na, nb = smooth_noise(rng, 5, 110, 1.2), smooth_noise(rng, 5, 110, 1.2)
    ya = AH * (0.18 + 0.62 * t) + na(t)
    yb = AH * (0.82 - 0.62 * t) + nb(t)
    c.line(list(zip(xs, ya)), w=3.2)
    d = ya - yb
    for i in range(0, len(xs) - 1, 5):
        c.line([(xs[i], yb[i]), (xs[min(i + 3, len(xs) - 1)], yb[min(i + 3, len(xs) - 1)])], w=3.2)
    idx = np.where(np.sign(d[:-1]) != np.sign(d[1:]))[0]
    if len(idx):
        i = idx[len(idx) // 2]
        c.circle(xs[i], ya[i], 44, fill=255, outline=acc(0), w=3)
        c.circle(xs[i], ya[i], 15, fill=acc(0))
    return c.done()


def concentric(rng):
    c = Canvas()
    cx, cy = W * 0.5, AH * 0.52
    r, k = 30, 0
    while r < 1100:
        c.circle(cx, cy, r, outline=0, w=3.2 if k % 2 == 0 else 1.4)
        r += 22; k += 1
    c.circle(cx, cy, 340, outline=acc(0), w=12)
    c.circle(cx, cy, 14, fill=acc(0))
    return c.done()


def tenuous(rng):
    c = Canvas()
    a = (W * 0.16, AH * 0.46, 150); b = (W * 0.85, AH * 0.55, 105)
    c.circle(*a[:2], a[2], fill=acc(0)); c.circle(*b[:2], b[2], fill=0)
    x0, x1 = a[0] + a[2] - 4, b[0] - b[2] + 4
    ts = np.linspace(0, 1, 400)
    xs = x0 + (x1 - x0) * ts
    ys = a[1] + (b[1] - a[1]) * ts + 95 * np.sin(np.pi * ts)
    pts = list(zip(xs, ys))
    lo, hi = int(0.56 * 400), int(0.66 * 400)
    c.line(pts[:lo + 1], w=1.9); c.line(pts[hi:], w=1.9)
    for off in (-3.5, 0.6, 3.8):
        seg = [(x, y + off * math.sin(math.pi * (i - lo) / (hi - lo))) for i, (x, y) in enumerate(pts[lo:hi + 1], lo)]
        c.line(seg, w=1.0)
    return c.done()


def cornucopia(rng):
    c = Canvas()
    P0, P1, P2, P3 = (np.array(v) for v in ([W * 0.11, AH * 0.16], [W * 0.03, AH * 0.66], [W * 0.27, AH * 0.84], [W * 0.45, AH * 0.52]))
    ts = np.linspace(0, 1, 300)
    B = ((1 - ts) ** 3)[:, None] * P0 + (3 * (1 - ts) ** 2 * ts)[:, None] * P1 + (3 * (1 - ts) * ts ** 2)[:, None] * P2 + (ts ** 3)[:, None] * P3
    dB = np.gradient(B, axis=0); T = dB / np.linalg.norm(dB, axis=1)[:, None]; N = np.stack([-T[:, 1], T[:, 0]], 1)
    rr = 4 + 150 * ts ** 1.7
    up, dn = B + N * rr[:, None], B - N * rr[:, None]
    c.poly([tuple(p) for p in np.vstack([up, dn[::-1]])], fill=255)
    c.line([tuple(p) for p in up], w=3); c.line([tuple(p) for p in dn], w=3)
    for j in range(30, 290, 16):
        q = [tuple(up[j] * (1 - u) ** 2 + 2 * (1 - u) * u * (B[j] + T[j] * rr[j] * 0.55) + u ** 2 * dn[j]) for u in np.linspace(0, 1, 20)]
        c.line(q, w=1.8)
    # spill of fruit, tumbling out of the mouth
    mouth, rE = B[-1], rr[-1]
    placed = []
    for _ in range(6000):
        r = rng.uniform(12, 72) if rng.uniform() < 0.45 else rng.uniform(7, 30)
        ang = rng.uniform(-0.55, 0.75); dist = 40 + rng.uniform(0, 1) ** 0.8 * 820
        x = mouth[0] + 30 + dist * math.cos(ang); y = mouth[1] + dist * math.sin(ang) + 0.00035 * dist ** 2
        if not (r < x < W - r * 0.3 and r < y < AH - r): continue
        if any((x - px) ** 2 + (y - py) ** 2 < (r + pr + 5) ** 2 for px, py, pr in placed): continue
        placed.append((x, y, r))
        if len(placed) > 75: break
    # the mouth: a dark opening
    ph = np.linspace(0, 2 * np.pi, 120)
    ell = [tuple(mouth + N[-1] * rE * math.cos(a) + T[-1] * rE * 0.38 * math.sin(a)) for a in ph]
    c.poly(ell, fill=0)
    c.line(ell + [ell[0]], w=3)
    for i, (x, y, r) in enumerate(placed):
        style = i % 3
        if style == 0: c.circle(x, y, r, fill=acc(0))
        elif style == 1: c.circle(x, y, r, fill=255, outline=0, w=3)
        else:
            c.circle(x, y, r, fill=255, outline=0, w=3); c.circle(x, y, r * 0.35, fill=acc(0))
    return c.done()


def liminal(rng):
    c = Canvas()
    x0 = W * 0.5
    y = 10
    while y < AH:
        c.line([(0, y), (x0 + rng.normal(30, 55), y)], w=2)
        y += 20
    x = 10
    while x < W:
        if x > x0 + rng.normal(-30, 55):
            c.line([(x, 0), (x, AH)], w=2, fill=acc(0))
        x += 20
    return c.done()


def ruminate(rng):
    c = Canvas()
    cx, cy, R = W * 0.5, AH * 0.5, 300
    th = np.linspace(0, 2 * np.pi, 500)
    base = R * (1 + 0.2 * np.sin(2 * th + 0.4) + 0.08 * np.cos(3 * th))
    for k in range(80):
        rot = math.radians(k * 0.9); sc = 1 - 0.0032 * k
        ox, oy = 7 * math.cos(k * 0.21), 7 * math.sin(k * 0.21)
        xs = cx + ox + sc * base * np.cos(th + rot) * 1.25
        ys = cy + oy + sc * base * np.sin(th + rot) * 0.95
        c.line(list(zip(xs, ys)), w=1.2, fill=acc(30))
    return c.done()


def trajectory(rng):
    c = Canvas()
    g = AH * 0.87
    c.line([(0, g), (W, g)], w=3)
    x0, x1, peak = W * 0.07, W * 0.92, AH * 0.12
    T = 1.0
    def pos(t):
        x = x0 + (x1 - x0) * t
        y = g - 4 * (g - peak) * t * (1 - t)
        return x, y
    c.line([pos(0), (x0 + 380, g - 380 * 4 * (g - peak) / (x1 - x0))], w=1.5, fill=140)
    for t in np.linspace(0, 0.62, 16):
        x, y = pos(t); c.circle(x, y, 11, fill=acc(0))
    for t in np.linspace(0.65, 1.0, 40):
        x, y = pos(t); c.circle(x, y, 3, fill=0)
    x, y = pos(1.0)
    c.line([(x - 18, g - 18), (x + 18, g + 18)], w=4); c.line([(x - 18, g + 18), (x + 18, g - 18)], w=4)
    return c.done()


def cacophony(rng):
    c = Canvas()
    xs = np.linspace(0, W, 1400)
    for k in range(26):
        yc = AH * rng.uniform(0.22, 0.78)
        kind = k % 3
        f = rng.uniform(0.01, 0.06); A = rng.uniform(15, 70)
        if kind == 0: y = yc + A * np.sign(np.sin(f * xs + rng.uniform(0, 6)))
        elif kind == 1: y = yc + A * (2 * ((f * xs / (2 * np.pi) + rng.uniform()) % 1) - 1)
        else: y = yc + A * np.sin(f * xs) + rng.normal(0, A * 0.35, len(xs))
        wid = rng.uniform(1.2, 3.6); v = int(rng.choice([0, 0, 60, 120]))
        c.line(list(zip(xs, y)), w=wid, fill=acc(0) if (v == 0 and k % 2) else v)
    return c.done()


def equanimous(rng):
    c = Canvas()
    n = 36; xs = np.linspace(-10, W + 10, 700); mid = (n - 1) / 2
    for i in range(n):
        y0 = AH * (0.04 + 0.92 * i / (n - 1))
        dd = abs(i - mid) / mid
        A = 52 * max(0.0, (dd - 0.28) / 0.72) ** 1.6
        noise = np.cumsum(rng.normal(0, 1, len(xs))); noise -= np.linspace(noise[0], noise[-1], len(xs))
        noise = noise / (np.abs(noise).max() + 1e-6)
        jag = A * (0.6 * noise + 0.4 * rng.uniform(-1, 1, len(xs)))
        c.line(list(zip(xs, y0 + jag)), w=1.8)
    c.circle(W / 2, AH / 2, 70, fill=255, outline=acc(0), w=5)
    return c.done()


def coalesce(rng):
    c = Canvas()
    cx, cy, R = W * 0.64, AH * 0.5, 98
    for _ in range(72):
        side = rng.uniform()
        if side < 0.55: sx, sy = rng.uniform(-40, W * 0.25), rng.uniform(0, AH)
        elif side < 0.78: sx, sy = rng.uniform(0, W), -30
        else: sx, sy = rng.uniform(0, W), AH + 30
        mx, my = (sx + cx) / 2 + rng.normal(0, 140), (sy + cy) / 2 + rng.normal(0, 140)
        for t in np.linspace(0, 1, 34) ** 0.8:
            x = (1 - t) ** 2 * sx + 2 * (1 - t) * t * mx + t ** 2 * cx
            y = (1 - t) ** 2 * sy + 2 * (1 - t) * t * my + t ** 2 * cy
            if (x - cx) ** 2 + (y - cy) ** 2 < (R + 6) ** 2: break
            c.circle(x, y, 1.5 + 5.5 * t ** 2, fill=0)
    c.circle(cx, cy, R, fill=acc(0))
    return c.done()


def labyrinthine(rng):
    c = Canvas()
    cell = 46; cols, rows = (W - 40) // cell, (AH - 40) // cell
    ox, oy = (W - cols * cell) / 2, (AH - rows * cell) / 2
    seen = np.zeros((rows, cols), bool)
    walls_h = np.ones((rows + 1, cols), bool); walls_v = np.ones((rows, cols + 1), bool)
    stack = [(rows // 2, cols // 2)]; seen[rows // 2, cols // 2] = True
    while stack:
        r, q = stack[-1]
        nb = [(r + dr, q + dq) for dr, dq in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= r + dr < rows and 0 <= q + dq < cols and not seen[r + dr, q + dq]]
        if not nb: stack.pop(); continue
        nr, nq = nb[rng.integers(len(nb))]
        if nr != r: walls_h[max(r, nr), q] = False
        else: walls_v[r, max(q, nq)] = False
        seen[nr, nq] = True; stack.append((nr, nq))
    walls_v[rows // 2, 0] = False
    for r in range(rows + 1):
        for q in range(cols):
            if walls_h[r, q]: c.line([(ox + q * cell, oy + r * cell), (ox + (q + 1) * cell, oy + r * cell)], w=4.5)
    for r in range(rows):
        for q in range(cols + 1):
            if walls_v[r, q]: c.line([(ox + q * cell, oy + r * cell), (ox + q * cell, oy + (r + 1) * cell)], w=4.5)
    c.circle(ox + (cols // 2 + 0.5) * cell, oy + (rows // 2 + 0.5) * cell, 14, fill=acc(0))
    return c.done()


def palpable(rng):
    c = Canvas()
    n = 46; xs = np.linspace(W * 0.07, W * 0.93, 500)
    cx = W * 0.5
    for i in range(n):
        y0 = AH * (0.16 + 0.8 * i / (n - 1))
        rowf = math.exp(-((i - n * 0.55) / (n * 0.2)) ** 2)
        bump = 230 * rowf * np.exp(-((xs - cx) / 150) ** 2)
        jitter = 6 * rowf * np.sin(xs * 0.08 + i) * np.exp(-((xs - cx) / 260) ** 2)
        ys = y0 - bump - np.abs(jitter)
        c.poly(list(zip(xs, ys)) + [(xs[-1], AH + 10), (xs[0], AH + 10)], fill=255)
        c.line(list(zip(xs, ys)), w=2.3, fill=acc(0) if rowf > 0.85 else 0)
    return c.done()


def dwindle(rng):
    c = Canvas()
    base = AH * 0.74; x = W * 0.06; r = 165
    c.line([(0, base), (W, base)], w=2, fill=120)
    while r > 1.2 and x < W:
        c.circle(x + r, base - r, r, fill=acc(0))
        x += 2 * r + max(8, r * 0.28); r *= 0.7
    return c.done()


def mellifluous(rng):
    c = Canvas()
    n = 24; xs = np.linspace(-10, W + 10, 700); mid = (n - 1) / 2
    env = 0.5 + 0.5 * np.exp(-((xs - W * 0.55) / (W * 0.3)) ** 2)
    for i in range(n):
        y0 = AH * (0.06 + 0.88 * i / (n - 1))
        ys = y0 + 42 * env * np.sin(2 * np.pi * xs / (W * 0.55) + i * 0.22) + 14 * np.sin(2 * np.pi * xs / (W * 0.21) + i * 0.15)
        w = 1.6 + 5.0 * math.exp(-((i - mid) / (n * 0.22)) ** 2)
        c.line(list(zip(xs, ys)), w=w, fill=acc(0) if w > 4 else 0)
    return c.done()


def ubiquitous(rng):
    c = Canvas()
    sp = 36; special = (rng.integers(8, 30), rng.integers(6, 20))
    for j, y in enumerate(np.arange(sp / 2, AH, sp)):
        for i, x in enumerate(np.arange(sp / 2, W, sp)):
            r = 6.5 + 3.5 * math.sin(x / 140 + y / 210) * math.cos(y / 170 - x / 400)
            if (i, j) == special: c.circle(x, y, 12, fill=acc(0))
            else: c.circle(x, y, r, outline=0, w=1.7)
    return c.done()


def untrammeled(rng):
    c = Canvas()
    xg = W * 0.3; gap = (AH * 0.445, AH * 0.555)
    n = 38
    for k in range(n):
        y0 = gap[0] + 6 + (gap[1] - gap[0] - 12) * k / (n - 1)
        slope = (k - (n - 1) / 2) / ((n - 1) / 2) * rng.uniform(0.6, 1.1)
        curv = rng.normal(0, 0.0009); ph = rng.uniform(0, 6)
        pts = []
        for x in np.linspace(0, W + 20, 400):
            if x < xg + 13: y = y0
            else:
                dx = x - xg - 13
                y = y0 + slope * dx * 0.9 + curv * dx ** 2 + 14 * math.sin(dx / 90 + ph) * min(1, dx / 300)
            pts.append((x, y))
        c.line(pts, w=1.8, fill=acc(0))
    c.rect(xg - 13, -5, xg + 13, gap[0], fill=0)
    c.rect(xg - 13, gap[1], xg + 13, AH + 5, fill=0)
    return c.done()


def nebulous(rng):
    """A cloud with no edge: hundreds of faint, overlapping rings around a few drifting centres."""
    c = Canvas()
    centres = [(W * rng.uniform(0.3, 0.7), AH * rng.uniform(0.35, 0.65)) for _ in range(4)]
    for k in range(650):
        cx, cy = centres[k % 4]
        x = cx + rng.normal(0, 150); y = cy + rng.normal(0, 85)
        r = abs(rng.normal(70, 45)) + 10
        v = int(rng.choice([60, 110, 150]))
        c.circle(x, y, r, outline=acc(v) if v == 110 else v, w=0.9)
    return c.done()


def inexorably(rng):
    c = Canvas()
    xb = W * 0.62
    side, step = 74, 108
    p0, p1 = np.array([-60, AH * 0.1]), np.array([W + 60, AH * 0.95])
    L = np.linalg.norm(p1 - p0); u = (p1 - p0) / L
    t_at_bar = (xb - p0[0]) / u[0]; yb = p0[1] + u[1] * t_at_bar
    c.rect(xb - 7, -5, xb + 7, yb - 95, fill=0)
    c.rect(xb - 7, yb + 95, xb + 7, AH + 5, fill=0)
    t = 0.0
    while t < L:
        x, y = p0 + u * t
        c.rect(x - side / 2, y - side / 2, x + side / 2, y + side / 2, fill=acc(0))
        t += step
    return c.done()


def kindling(rng):
    c = Canvas()
    g = AH * 0.92; ax_, ay = W * 0.5, AH * 0.36
    for k in range(17):
        bx = W * 0.5 + (k - 8) * 27 + rng.normal(0, 5)
        dx, dy = ax_ - bx, ay - g
        L = math.hypot(dx, dy); ext = rng.uniform(30, 70)
        ex, ey = ax_ + dx / L * ext + rng.normal(0, 6), ay + dy / L * ext
        c.line([(bx, g), (ex, ey)], w=rng.uniform(6, 9))
    c.line([(W * 0.3, g + 4), (W * 0.7, g + 4)], w=3)
    for k in range(40):
        h = rng.uniform(0, 1) ** 1.3
        y = ay - 70 - h * (ay - 70 - 25)
        x = ax_ + 110 * math.sin(h * 6 + k * 0.7) * h + rng.normal(0, 14 + 55 * h)
        c.circle(x, y, 9 * (1 - h) + 2, fill=acc(int(30 + 120 * h)))
    return c.done()


def reverberation(rng):
    c = Canvas()
    sx, sy = W * 0.1, AH * 0.5
    c.circle(sx, sy, 20, fill=acc(0))
    for k in range(24):
        r = 60 + k * 50
        w = 1.2 + 7 * math.exp(-k * 0.16)
        fill = int(min(170, k * 7))
        gapf = min(0.85, k * 0.04)
        angs = np.linspace(-0.85, 0.85, 90)
        seg = 3 + int((1 - gapf) * 6); stride = seg + 1 + int(gapf * 8)
        for i in range(0, len(angs) - seg, stride):
            a = angs[i:i + seg + 1]
            c.line(list(zip(sx + r * np.cos(a), sy + r * np.sin(a))), w=w, fill=fill)
    return c.done()


def sinuous(rng):
    c = Canvas()
    xs = np.linspace(-80, W + 80, 900)
    ys = AH * 0.5 + 230 * np.sin(2 * np.pi * xs / (W * 0.95) + 0.3) + 60 * np.sin(2 * np.pi * xs / (W * 0.37) + 1.1)
    dx, dy = np.gradient(xs), np.gradient(ys); L = np.hypot(dx, dy); nx, ny = -dy / L, dx / L
    taper = 0.55 + 0.45 * np.sin(2 * np.pi * xs / (W * 1.3) + 0.6) ** 2
    for o in np.linspace(-120, 120, 25):
        c.line(list(zip(xs + nx * o * taper, ys + ny * o * taper)), w=2, fill=acc(0))
    return c.done()


def equilibrium(rng):
    c = Canvas()
    by = AH * 0.6; fx = W * 0.5
    c.poly([(fx, by + 4), (fx - 70, by + 130), (fx + 70, by + 130)], fill=0)
    c.line([(W * 0.06, by + 132), (W * 0.94, by + 132)], w=2, fill=120)
    c.line([(W * 0.08, by), (W * 0.92, by)], w=6)
    r1 = 58; x1 = fx - W * 0.36
    c.circle(x1, by - 3 - r1, r1, fill=acc(0))
    r2 = 160; x2 = fx + W * 0.2
    cx2, cy2 = x2, by - 3 - r2
    c.circle(cx2, cy2, r2, fill=255, outline=0, w=3)
    for y in np.arange(cy2 - r2 + 12, cy2 + r2, 14):
        h = math.sqrt(max(0, r2 ** 2 - (y - cy2) ** 2)) - 6
        if h > 0: c.line([(cx2 - h, y), (cx2 + h, y)], w=1.4, fill=90)
    return c.done()


def intermittent(rng):
    c = Canvas()
    rows = 30
    for j in range(rows):
        y = AH * (0.06 + 0.88 * j / (rows - 1))
        mean_on, mean_off = rng.uniform(25, 110), rng.uniform(12, 70)
        x = W * 0.05 + rng.uniform(0, 30)
        while x < W * 0.95:
            on = rng.exponential(mean_on); x2 = min(W * 0.95, x + max(6, on))
            c.line([(x, y), (x2, y)], w=6 if j % 7 else 9, fill=0 if j % 7 else acc(0))
            x = x2 + max(8, rng.exponential(mean_off))
    return c.done()


def archipelago(rng):
    gx, gy = np.meshgrid(np.linspace(0, W, 702), np.linspace(0, AH, 490))
    F = np.zeros_like(gx)
    for _ in range(16):
        bx, by = rng.uniform(0.05, 0.95) * W, rng.uniform(0.1, 0.9) * AH
        s = rng.uniform(40, 130); a = rng.uniform(0.6, 1.2)
        F += a * np.exp(-(((gx - bx) / s) ** 2 + ((gy - by) / (s * rng.uniform(0.6, 1.2))) ** 2) / 2)
    F += 0.08 * np.sin(gx / 37) * np.cos(gy / 29)
    sea = 0.45
    fig, ax = mpl_axes()
    rowmask = (np.floor(gy / 9) % 2 == 0) & (F < sea)
    if COLOR:
        hatch = np.ones(F.shape + (3,)); hatch[rowmask] = 0.45 * np.array(ACCENT) / 255 + 0.55
        ax.imshow(hatch, extent=(0, W, AH, 0), interpolation="nearest")
    else:
        hatch = np.ones_like(F); hatch[rowmask] = 0.7
        ax.imshow(hatch, cmap="gray", vmin=0, vmax=1, extent=(0, W, AH, 0), interpolation="nearest")
    land = np.ma.masked_where(F < sea, F)
    ax.contourf(gx, gy, land, levels=[sea, 99], colors=["white"])
    ax.contour(gx, gy, F, levels=[sea], colors="black", linewidths=2.6)
    ax.contour(gx, gy, F, levels=np.arange(sea + 0.12, 3, 0.12), colors="black", linewidths=0.9)
    return from_fig(fig)


def imperceptibly(rng):
    c = Canvas()
    cols, rows = 13, 9; sp = min(W / (cols + 0.6), AH / (rows + 0.6)); side = sp * 0.6
    ox, oy = (W - cols * sp) / 2 + sp / 2, (AH - rows * sp) / 2 + sp / 2
    N = cols * rows
    for k in range(N):
        i, j = k % cols, k // cols
        cx, cy = ox + i * sp, oy + j * sp
        a = math.radians(45 * k / (N - 1))
        pts = [(cx + side / 2 * (math.cos(a) * dx - math.sin(a) * dy), cy + side / 2 * (math.sin(a) * dx + math.cos(a) * dy)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
        if k == N - 1:
            c.poly(pts[:-1], fill=acc(0))
        c.line(pts, w=3)
    return c.done()


ART = {name: fn for name, fn in globals().items() if callable(fn) and getattr(fn, "__module__", None) == __name__
       and name not in ("Canvas", "Acc", "acc", "col", "mcol", "pts_unscale", "smooth_noise", "from_fig", "mpl_axes")}
