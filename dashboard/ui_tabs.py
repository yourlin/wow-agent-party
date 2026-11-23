"""Game tab textures for the dashboard (local client files only).

Interface\\PaperDollInfoFrame\\UI-Character-{Active,InActive}Tab.blp are the red tabs under the character /
talent frames. Saved as assets/ui/tab_active.png and tab_inactive.png (BLP -> PNG, original size).
Run inside dashboard/.venv, same as icons.py.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import icons  # noqa: E402

OUT = os.path.join(HERE, "assets", "ui")
FILES = {"tab_active": "Interface\\PaperDollInfoFrame\\UI-Character-ActiveTab.blp",
         "tab_inactive": "Interface\\PaperDollInfoFrame\\UI-Character-InActiveTab.blp"}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    from PIL import Image
    for k, p in FILES.items():
        png = os.path.join(OUT, f"{k}.png")
        ok = icons.blp_to_png(p, png, size=None)
        print(k, ok, Image.open(png).size if ok else "")
