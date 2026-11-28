"""Blink layers for the cast puppets (like ai-videos' make_blink.py, rebuilt for this repo).

    .venv/bin/python studio/make_blinks.py all          # writes puppet/cast/<id>/blink_<pose>.png + rig.json "blink"
    .venv/bin/python studio/make_blinks.py raju --sheet # also writes work/blinks/<id>.png to check by eye

For each pose, the eyes are found automatically: the two biggest near-white blobs (the eye whites) in the
face area above the mouth. A blink layer covers each eye with the skin colour just below it and draws a
closed-eye line, so build_story.py can flash it for ~0.12 s every few seconds.
Per-character overrides in cast/<id>/profile.json -> art.eyes: {"<pose>": [[x0,y0,x1,y1], [x0,y0,x1,y1]]}
or {"<pose>": null} to skip a pose (e.g. eyes already closed or hidden).
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INK = (43, 43, 43, 255)


def mouth_centre(cid):
    pdir = os.path.join(ROOT, "puppet", "cast", cid)
    f = "mouth_open.png" if os.path.exists(os.path.join(pdir, "mouth_open.png")) else "mouth_wide.png"
    a = np.asarray(Image.open(os.path.join(pdir, f)))[..., 3]
    ys, xs = np.nonzero(a > 40)
    return float(xs.mean()), float(ys.mean())


def find_eyes(rgba, mouth, fig_h):
    """two eye boxes (x0, y0, x1, y1) in canvas pixels, or None"""
    h, w = rgba.shape[:2]
    mx, my = mouth
    s = fig_h / 620.0
    x0, x1 = int(max(mx - 140 * s, 0)), int(min(mx + 140 * s, w))
    y0, y1 = int(max(my - 140 * s, 0)), int(max(my - 12 * s, 1))
    win = rgba[y0:y1, x0:x1]
    white = (win[..., 3] > 200) & (win[..., :3].min(axis=2) > 222)
    lab, n = ndimage.label(white)
    comps = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        area = len(xs)
        if area < 60 * s * s or area > 2600 * s * s:
            continue
        bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        if bw > 3.2 * bh or bh > 3.2 * bw:
            continue
        comps.append((area, (xs.min() + x0, ys.min() + y0, xs.max() + x0, ys.max() + y0)))
    comps.sort(reverse=True)
    best, score = None, 0
    for i in range(len(comps)):
        for j in range(i + 1, len(comps)):
            (a1, b1), (a2, b2) = comps[i], comps[j]
            cy1, cy2 = (b1[1] + b1[3]) / 2, (b2[1] + b2[3]) / 2
            cx1, cx2 = (b1[0] + b1[2]) / 2, (b2[0] + b2[2]) / 2
            if abs(cy1 - cy2) > 18 * s or abs(cx1 - cx2) < 20 * s or abs(cx1 - cx2) > 150 * s:
                continue
            if max(a1, a2) > 3.5 * min(a1, a2):
                continue
            sc = a1 + a2
            if sc > score:
                best, score = sorted([b1, b2]), sc
    return best


def skin_below(rgba, box):
    x0, y0, x1, y1 = box
    h = y1 - y0
    band = rgba[y1 + 3: y1 + 3 + max(int(h * 0.6), 6), x0: x1 + 1]
    px = band.reshape(-1, 4)
    px = px[(px[:, 3] > 200) & (px[:, :3].sum(axis=1) > 260) & (px[:, :3].min(axis=1) < 235)]
    if len(px) < 10:
        band = rgba[max(y0 - h, 0): y0 - 2, x0: x1 + 1].reshape(-1, 4)
        px = band[(band[:, 3] > 200) & (band[:, :3].sum(axis=1) > 260) & (band[:, :3].min(axis=1) < 235)]
    if len(px) < 10:
        return (232, 180, 140, 255)
    return tuple(int(v) for v in np.median(px[:, :3], axis=0)) + (255,)


def lid_layer(rgba, eyes, skin_at=None):
    h, w = rgba.shape[:2]
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    for box in eyes:
        x0, y0, x1, y1 = box
        pad_x, pad_y = 4, 3
        if skin_at:
            sx, sy = skin_at
            skin = tuple(int(v) for v in np.median(rgba[sy - 3:sy + 4, sx - 3:sx + 4, :3].reshape(-1, 3), axis=0)) + (255,)
        else:
            skin = skin_below(rgba, box)
        d.ellipse([x0 - pad_x, y0 - pad_y, x1 + pad_x, y1 + pad_y], fill=skin)
        cy = y0 + (y1 - y0) * 0.62
        lw = max(3, int((x1 - x0) * 0.12))
        d.arc([x0 - pad_x * 0.4, cy - (y1 - y0) * 0.35, x1 + pad_x * 0.4, cy + (y1 - y0) * 0.35], start=10, end=170, fill=INK, width=lw)
    return out


def build(cid, sheet=False):
    pdir = os.path.join(ROOT, "puppet", "cast", cid)
    rig = json.load(open(os.path.join(pdir, "rig.json")))
    prof = json.load(open(os.path.join(ROOT, "cast", cid, "profile.json")))
    overrides = prof.get("art", {}).get("eyes", {})
    mouth = mouth_centre(cid)
    found = {}
    previews = []
    for pose in rig["poses"]:
        img = Image.open(os.path.join(pdir, f"pose_{pose}.png")).convert("RGBA")
        rgba = np.asarray(img)
        # eye boxes are hand-set per pose (profile art.eyes); the automatic finder is only a fallback with --auto
        eyes = overrides.get(pose) if pose in overrides else (find_eyes(rgba, mouth, rig["figure_height"]) if "--auto" in sys.argv else None)
        out = os.path.join(pdir, f"blink_{pose}.png")
        if eyes:
            lid_layer(rgba, eyes, prof.get("art", {}).get("eye_skin_at")).save(out)
            found[pose] = [list(map(int, b)) for b in eyes]
        elif os.path.exists(out):
            os.remove(out)
        if sheet:
            prev = img.copy()
            if eyes:
                prev.alpha_composite(Image.open(out))
            previews.append((pose, img, prev))
    rig["blink"] = sorted(found)
    json.dump(rig, open(os.path.join(pdir, "rig.json"), "w"), indent=2, ensure_ascii=False)
    if sheet:
        os.makedirs(os.path.join(ROOT, "work", "blinks"), exist_ok=True)
        cw, ch = rig["canvas"]
        crop_h = int(ch * 0.45)
        sh = Image.new("RGBA", (cw * len(previews), crop_h * 2), (255, 255, 255, 255))
        for i, (_, a, b) in enumerate(previews):
            sh.alpha_composite(a.crop((0, 0, cw, crop_h)), (i * cw, 0))
            sh.alpha_composite(b.crop((0, 0, cw, crop_h)), (i * cw, crop_h))
        sh.convert("RGB").save(os.path.join(ROOT, "work", "blinks", f"{cid}.png"))
    return found


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sheet = "--sheet" in sys.argv
    ids = sorted(os.listdir(os.path.join(ROOT, "puppet", "cast"))) if args == ["all"] else args
    for cid in ids:
        if not os.path.exists(os.path.join(ROOT, "puppet", "cast", cid, "rig.json")):
            continue
        f = build(cid, sheet)
        print(f"{cid:9s} blink poses: {', '.join(sorted(f)) or '-'}")


if __name__ == "__main__":
    main()
