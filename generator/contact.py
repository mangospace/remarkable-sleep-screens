"""Make preview sheets: python generator/contact.py batches/batch_01 previews/batch_01 [per_sheet] [cols]"""
import glob, os, sys
from PIL import Image, ImageDraw

d, prefix = sys.argv[1], sys.argv[2]
per = int(sys.argv[3]) if len(sys.argv) > 3 else 15
cols = int(sys.argv[4]) if len(sys.argv) > 4 else 3
files = sorted(glob.glob(os.path.join(d, "[0-9][0-9][0-9]-*.png")))
tw = 456; th = int(tw * 1872 / 1404); g = 18
for s in range(0, len(files), per):
    chunk = files[s:s + per]
    rows = (len(chunk) + cols - 1) // cols
    sheet = Image.new("L", (cols * tw + (cols + 1) * g, rows * th + (rows + 1) * g), 200)
    for i, f in enumerate(chunk):
        im = Image.open(f).convert("L").resize((tw, th), Image.LANCZOS)
        x, y = g + (i % cols) * (tw + g), g + (i // cols) * (th + g)
        sheet.paste(im, (x, y))
    out = f"{prefix}_{s // per + 1}.png"
    sheet.save(out, optimize=True)
    print(out, sheet.size)
