"""Cut the 1.12 class icon atlas into one PNG per class (local client files only)."""
import os
import sys
from io import BytesIO

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import icons  # noqa: E402

# FrameXML CLASS_ICON_TCOORDS (left, right, top, bottom)
TC = {"warrior": (0, .25, 0, .25), "mage": (.25, .5, 0, .25), "rogue": (.5, .75, 0, .25),
      "druid": (.75, 1, 0, .25), "hunter": (0, .25, .25, .5), "shaman": (.25, .5, .25, .5),
      "priest": (.5, .75, .25, .5), "warlock": (.75, 1, .25, .5), "paladin": (0, .25, .5, .75)}
SRC = ["Interface\\Glues\\CharacterCreate\\UI-CharacterCreate-Classes.blp",
       "Interface\\WorldStateFrame\\Icons-Classes.blp"]


def main():
    from PIL import Image
    b = next((icons.read_mpq(p) for p in SRC if icons.read_mpq(p)), None)
    if not b:
        print("class atlas not found")
        return 1
    im = Image.open(BytesIO(b)).convert("RGBA")
    w, h = im.size
    out = os.path.join(HERE, "assets", "icons")
    os.makedirs(out, exist_ok=True)
    for cls, (l, r, t, btm) in TC.items():
        im.crop((int(l * w), int(t * h), int(r * w), int(btm * h))).save(
            os.path.join(out, f"class_{cls}.png"), optimize=True)
    print("ok", w, h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
