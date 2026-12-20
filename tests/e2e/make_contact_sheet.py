"""Generate labeled visual QA contact sheets (mobile + desktop) from qa-artifacts/report.json."""
import json
import os
import sys
from PIL import Image, ImageDraw, ImageFont


def make_sheet(items, out_path, cols, cell_w, cell_h, title):
    if not items:
        return
    rows = (len(items) + cols - 1) // cols
    pad = 18
    header_h = 48
    caption_h = 30
    total_w = pad + cols * (cell_w + pad)
    total_h = header_h + pad + rows * (cell_h + caption_h + pad)
    canvas = Image.new("RGB", (total_w, total_h), (12, 17, 28))
    draw = ImageDraw.Draw(canvas)
    try:
        font_title = ImageFont.truetype("arialbd.ttf", 22)
        font_cap = ImageFont.truetype("arial.ttf", 14)
    except Exception:
        font_title = ImageFont.load_default()
        font_cap = ImageFont.load_default()

    draw.text((pad, 12), title, fill=(248, 250, 252), font=font_title)

    for idx, item in enumerate(items):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (cell_w + pad)
        y0 = header_h + pad + r * (cell_h + caption_h + pad)
        # Card backdrop
        draw.rectangle([x0 - 2, y0 - 2, x0 + cell_w + 2, y0 + cell_h + caption_h + 2], fill=(24, 33, 52), outline=(56, 72, 102), width=2)
        img = Image.open(item["fullPath"]).convert("RGB")
        img.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
        ox = x0 + (cell_w - img.width) // 2
        oy = y0 + (cell_h - img.height) // 2
        canvas.paste(img, (ox, oy))
        label = f"{item['fileName'].replace('.png', '')}: {item['caption']}"
        if len(label) > 52:
            label = label[:49] + "..."
        draw.text((x0 + 8, y0 + cell_h + 7), label, fill=(226, 232, 240), font=font_cap)

    canvas.save(out_path, optimize=True)
    print(f"CONTACT_SHEET_OK: {out_path} ({total_w}x{total_h})")


def main():
    out_dir = sys.argv[1]
    report = json.loads(open(os.path.join(out_dir, "report.json"), "r", encoding="utf-8").read())
    shots = report.get("screenshots", [])
    mobile = [s for s in shots if "_mobile_" in s["fileName"]]
    desktop = [s for s in shots if "_desktop_" in s["fileName"]]

    if mobile:
        make_sheet(
            mobile,
            os.path.join(out_dir, "qa_contact_mobile.png"),
            cols=5,
            cell_w=260,
            cell_h=460,
            title=f"HERO-TABLETOP — Mobile WebGL2 Visual QA ({report['passed']}/{report['total']} Passed)",
        )
    if desktop:
        make_sheet(
            desktop,
            os.path.join(out_dir, "qa_contact_desktop.png"),
            cols=3,
            cell_w=480,
            cell_h=300,
            title=f"HERO-TABLETOP — Desktop Three.js Visual QA ({report['passed']}/{report['total']} Passed)",
        )


if __name__ == "__main__":
    main()
