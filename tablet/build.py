"""Build the self-contained ../install.sh from install.template.sh and the files it embeds."""
from pathlib import Path

here = Path(__file__).resolve().parent
out = here.parent / "install.sh"
text = (here / "install.template.sh").read_text()
for name in ("sleepscreens.sh", "sleepscreens.service", "sleepscreens-boot.service"):
    body = (here / name).read_text().rstrip("\n")
    assert "SS_EOF" not in body, name
    text = text.replace(f"@@{name}@@", body)
assert "@@" not in text
out.write_text(text)
out.chmod(0o755)
print("wrote", out)
