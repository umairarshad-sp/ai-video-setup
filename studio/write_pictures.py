"""Picture puzzles (2026-12-10), built on the Instagram review (planning/INSTAGRAM_REVIEW.md):
skip rate under 35% came only from reels whose FIRST FRAME is a big picture of the puzzle.

Rules: the puzzle covers about 40-45% of the screen from frame 1, with numbered options; hook of six words
or fewer; the first spoken line is the question; countdown by about 4 s, answer by about 8 s, 15-20 s in
total; a share prompt at the end; the last shot repeats the first so it loops.

    python3 studio/write_pictures.py   -> episodes/pic_gears/ropes/key/kite/triangles/scale.json
"""
import json, math, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INK = "#2B2B2B"
PX, PY, PW, PH = 40, 490, 1000, 790          # the puzzle panel (frame px)
SHARE = "IS DOST KO BHEJO JO GALAT JAWAB DEGA!"


def ln(cap, say, en, **k):
    return {"who": "foxley", "caption": cap, "say": say, "en": en, **k}


def badge_svg(n, x, y, r=34):
    return (f'<g><circle cx="{x}" cy="{y}" r="{r}" fill="#F2B134" stroke="{INK}" stroke-width="6"/>'
            f'<text x="{x}" y="{y + r * 0.36:.0f}" text-anchor="middle" font-family="Nunito" font-weight="900" font-size="{r * 1.1:.0f}" fill="{INK}">{n}</text></g>')


def panel(svg_inner, extra_html=""):
    return (f'<div style="position:absolute;left:{PX}px;top:{PY}px;width:{PW}px;height:{PH}px;background:rgba(255,250,238,0.96);'
            f'border:9px solid {INK};border-radius:34px;box-shadow:0 14px 0 {INK}"></div>'
            f'<svg style="position:absolute;left:{PX}px;top:{PY}px;width:{PW}px;height:{PH}px;overflow:visible" viewBox="0 0 {PW} {PH}">{svg_inner}</svg>'
            + extra_html)


def chip(series_no):
    return (f'<div style="position:absolute;right:28px;top:196px;background:#C8342B;color:#fff;font-weight:900;font-size:30px;'
            f'padding:6px 18px;border:5px solid {INK};border-radius:20px">PAHELI #{series_no}</div>')


def share_tag():
    return (f'<div id="{{sid}}-share" style="position:absolute;left:60px;right:60px;top:1295px;text-align:center;opacity:0">'
            f'<span style="display:inline-block;background:#1F4E5F;color:#fff;font-weight:900;font-size:40px;line-height:1.15;'
            f'padding:10px 24px;border:6px solid {INK};border-radius:22px">{SHARE}</span></div>')


def ov(html, js=(), sfx=()):
    return {"html": html, "js": list(js), "sfx": [list(s) for s in sfx]}


# ------------------------------------------------------------------ 1. gears
GEARS = [(130, 300, True), (290, 392, False), (450, 300, False), (610, 392, False), (770, 300, False)]
GEAR_OPT = {1: 1, 3: 2, 4: 3}       # gear index -> option number; answer = option 3 (gear 4 turns like the red one)


def gear_path(r=82, teeth=12, depth=16):
    pts = []
    for k in range(teeth * 4):
        a = k / (teeth * 4) * 2 * math.pi
        rr = r + depth if k % 4 in (1, 2) else r
        pts.append(f"{rr * math.cos(a):.1f},{rr * math.sin(a):.1f}")
    return "M" + " L".join(pts) + "Z"


def gears(spin_at=None):
    g = gear_path()
    s = ""
    for i, (x, y, red) in enumerate(GEARS):
        off = 15 if i % 2 else 0
        s += (f'<g transform="translate({x},{y})"><g id="{{sid}}-g{i}" transform="rotate({off})">'
              f'<path d="{g}" fill="{"#E8432B" if red else "#B0B7C3"}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
              f'<circle r="26" fill="#fff" stroke="{INK}" stroke-width="6"/></g></g>')
    # clockwise arrow on the red gear
    s += (f'<path d="M{130 - 70},{300 - 130} A 120 120 0 0 1 {130 + 75},{300 - 125}" fill="none" stroke="#C8342B" stroke-width="12" stroke-linecap="round"/>'
          f'<path d="M{130 + 58},{300 - 150} L{130 + 92},{300 - 120} L{130 + 50},{300 - 100}Z" fill="#C8342B"/>')
    for gi, opt in GEAR_OPT.items():
        x, y, _ = GEARS[gi]
        s += badge_svg(opt, x, y + (130 if y > 350 else -130))
    js, sfx = [], []
    if spin_at:
        for i, (x, y, _) in enumerate(GEARS):
            d = 360 if i % 2 == 0 else -360
            js.append(f'tl.to("#{{sid}}-g{i}", {{rotation: "+={d}", svgOrigin: "0 0", duration: 3, ease: "none"}}, {spin_at});')
        for i, (x, y, _) in enumerate(GEARS):
            cw = i % 2 == 0
            s += (f'<text id="{{sid}}-dir{i}" x="{x}" y="{y + 8}" text-anchor="middle" font-family="Nunito" font-weight="900" font-size="28" '
                  f'fill="{"#C8342B" if cw else "#1F4E5F"}" opacity="0">{"SEEDHA" if cw else "ULTA"}</text>')
            js.append(f'tl.to("#{{sid}}-dir{i}", {{opacity: 1, duration: 0.2}}, {spin_at}+{0.4 + 0.35 * i:.2f});')
        sfx.append(["whoosh", spin_at])
    return s, js, sfx


# ------------------------------------------------------------------ 2. ropes
ROPES = {1: "M200 690 C 200 420, 820 520, 820 170", 2: "M500 690 C 500 380, 180 500, 180 170", 3: "M800 690 C 800 400, 470 470, 500 170"}
ROPE_ANS = 2


def bucket(x, y):
    return (f'<g id="{{sid}}-bucket" transform="translate({x},{y})"><path d="M-48 0 h96 l-12 78 h-72z" fill="#8A5A2B" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
            f'<path d="M-48 0 q48 -40 96 0" fill="none" stroke="{INK}" stroke-width="5"/><rect x="-50" y="22" width="100" height="10" fill="#5A3A1E"/></g>')


def bell(x, y):
    return (f'<g transform="translate({x},{y})"><path d="M-38 70 q0 -70 38 -70 q38 0 38 70z" fill="#F2B134" stroke="{INK}" stroke-width="6"/>'
            f'<circle cy="78" r="10" fill="{INK}"/></g>')


def lantern(x, y):
    return (f'<g transform="translate({x},{y})"><rect x="-28" y="8" width="56" height="70" rx="8" fill="#FFE680" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="-34" y="0" width="68" height="14" fill="#8A5A2B" stroke="{INK}" stroke-width="5"/></g>')


def ropes(pull_at=None):
    s = f'<rect x="80" y="150" width="840" height="22" rx="10" fill="#6B3F22" stroke="{INK}" stroke-width="6"/>'
    s += bucket(180, 176) + lantern(500, 176) + bell(820, 176)
    for n, d in ROPES.items():
        s += f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="20" stroke-linecap="round"/>'
        s += f'<path d="{d}" fill="none" stroke="#D9A15A" stroke-width="11" stroke-linecap="round"/>'
    js, sfx = [], []
    if pull_at:
        d = ROPES[ROPE_ANS]
        s += (f'<path id="{{sid}}-hl" d="{d}" fill="none" stroke="#E8432B" stroke-width="12" stroke-linecap="round" '
              f'pathLength="100" style="stroke-dasharray:100;stroke-dashoffset:100"/>')
        js += [f'tl.to("#{{sid}}-hl", {{strokeDashoffset: 0, duration: 1.6, ease: "none"}}, {pull_at});',
               f'tl.to("#{{sid}}-bucket", {{y: "-=70", duration: 0.6, ease: "back.out(2)"}}, {pull_at}+1.7);']
        sfx += [["whoosh", pull_at], ["pop", f"{pull_at}+1.7"]]
    for n, x in ((1, 200), (2, 500), (3, 800)):
        s += f'<rect x="{x - 50}" y="690" width="100" height="34" rx="14" fill="#8A5A2B" stroke="{INK}" stroke-width="6"/>' + badge_svg(n, x, 752 - 4, 30)
    return s, js, sfx


# ------------------------------------------------------------------ 3. key and lock
LOCK_TEETH = [3, 1, 2, 3]
KEYS = {1: [3, 1, 2, 3], 2: [3, 2, 1, 3], 3: [1, 3, 2, 3]}
KEY_ANS = 1


def blade(teeth, x, y, fill):
    """a key blade 260 wide, teeth hanging down; depth levels 18/42/66"""
    d = f"M{x},{y} h260 v26"
    for i, t in enumerate(reversed(teeth)):
        h = {1: 18, 2: 42, 3: 66}[t]
        x0 = x + 260 - i * 65
        d += f" L{x0 - 10},{y + 26 + h} L{x0 - 55},{y + 26 + h} L{x0 - 65},{y + 26}"
    d += f" L{x},{y + 26}Z"
    return f'<path d="{d}" fill="{fill}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'


def key_shape(teeth, x, y, kid):
    return (f'<g id="{{sid}}-{kid}"><circle cx="{x - 50}" cy="{y + 30}" r="52" fill="#F2B134" stroke="{INK}" stroke-width="6"/>'
            f'<circle cx="{x - 50}" cy="{y + 30}" r="18" fill="rgba(255,250,238,1)" stroke="{INK}" stroke-width="5"/>'
            + blade(teeth, x, y, "#F2B134") + '</g>')


def key_lock(open_at=None):
    s = (f'<g id="{{sid}}-shackle"><path d="M380 200 v-70 q0 -90 120 -90 q120 0 120 90 v70" fill="none" stroke="#9E9E9E" stroke-width="34"/>'
         f'<path d="M380 200 v-70 q0 -90 120 -90 q120 0 120 90 v70" fill="none" stroke="{INK}" stroke-width="6"/></g>'
         f'<rect x="300" y="180" width="400" height="250" rx="40" fill="#C98A1C" stroke="{INK}" stroke-width="8"/>'
         + blade(LOCK_TEETH, 370, 250, "#3A2410"))
    ys = {1: 455, 2: 565, 3: 675}
    for n, y in ys.items():
        s += key_shape(KEYS[n], 400, y, f"k{n}") + badge_svg(n, 120, y + 30, 32)
    js, sfx = [], []
    if open_at:
        js += [f'tl.to("#{{sid}}-k{KEY_ANS}", {{x: -30, y: {250 - ys[KEY_ANS]}, duration: 0.8, ease: "power2.inOut"}}, {open_at});',
               f'tl.to("#{{sid}}-shackle", {{y: -60, duration: 0.4, ease: "back.out(3)"}}, {open_at}+1.0);']
        for n in KEYS:
            if n != KEY_ANS:
                js.append(f'tl.to("#{{sid}}-k{n}", {{opacity: 0.25, duration: 0.3}}, {open_at});')
        sfx += [["whoosh", open_at], ["reveal", f"{open_at}+1.0"]]
    return s, js, sfx


# ------------------------------------------------------------------ 4. kite shadow
def kite(x, y, scale, fill, tail_dir=1, bows=3, kid=None):
    i = f' id="{{sid}}-{kid}"' if kid else ""
    body = (f'<path d="M0,-90 L62,0 L0,90 L-62,0Z" fill="{fill}" stroke="{INK if fill != INK else INK}" stroke-width="6" stroke-linejoin="round"/>'
            + (f'<path d="M0,-90 L-62,0 L0,0Z" fill="#F2B134" stroke="{INK}" stroke-width="5"/><path d="M0,-90 V90 M-62,0 H62" stroke="{INK}" stroke-width="4"/>' if fill != INK else ""))
    tail = f'<path d="M0,90 q{40 * tail_dir},40 {10 * tail_dir},90 q{-30 * tail_dir},40 {20 * tail_dir},90" fill="none" stroke="{INK}" stroke-width="7"/>'
    pts = [(14 * tail_dir, 132), (10 * tail_dir, 182), (24 * tail_dir, 236)][:bows]
    bw = "".join(f'<path d="M{bx - 22},{by - 13} L{bx + 22},{by + 13} L{bx + 22},{by - 13} L{bx - 22},{by + 13}Z" fill="{"#E8432B" if fill != INK else INK}" stroke="{INK}" stroke-width="3"/>' for bx, by in pts)
    return f'<g{i} transform="translate({x},{y}) scale({scale})">{body}{tail}{bw}</g>'


KITE_OPTS = {1: dict(tail_dir=-1, bows=3), 2: dict(tail_dir=1, bows=2), 3: dict(tail_dir=1, bows=3)}
KITE_ANS = 3


def kites(show_at=None):
    s = (kite(140, 250, 1.2, "#2E9E4F", 1, 3)
         + f'<path d="M265 80 V650" stroke="#C9B48A" stroke-width="6" stroke-dasharray="14 12"/>'
         + f'<text x="140" y="720" text-anchor="middle" font-family="Nunito" font-weight="900" font-size="34" fill="#1F4E5F">PATANG</text>')
    for n, x in ((1, 410), (2, 630), (3, 850)):
        s += kite(x, 250, 1.2, INK, kid=f"s{n}", **KITE_OPTS[n]) + badge_svg(n, x, 705, 34)
    js, sfx = [], []
    if show_at:
        s += f'<ellipse id="{{sid}}-ring" cx="850" cy="380" rx="120" ry="330" fill="none" stroke="#C8342B" stroke-width="12" opacity="0"/>'
        js += [f'tl.fromTo("#{{sid}}-ring", {{opacity: 0, scale: 1.5, svgOrigin: "850 380"}}, {{opacity: 1, scale: 1, svgOrigin: "850 380", duration: 0.35, ease: "back.out(2)"}}, {show_at}+0.4);']
        for n in (1, 2):
            js.append(f'tl.to("#{{sid}}-s{n}", {{opacity: 0.25, duration: 0.3}}, {show_at});')
        sfx.append(["reveal", f"{show_at}+0.4"])
    return s, js, sfx


# ------------------------------------------------------------------ 5. count the triangles
A, BL, BR = (500, 90), (140, 600), (860, 600)
C1, C2 = (380, 600), (620, 600)
HY = 380


def at_y(p, q, y):
    return p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])


def triangles(count_at=None):
    s = (f'<path d="M{A[0]},{A[1]} L{BR[0]},{BR[1]} L{BL[0]},{BL[1]}Z" fill="#FFF3C4" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>'
         f'<path d="M{A[0]},{A[1]} L{C1[0]},{C1[1]} M{A[0]},{A[1]} L{C2[0]},{C2[1]}" stroke="{INK}" stroke-width="8"/>'
         f'<path d="M{at_y(A, BL, HY):.0f},{HY} L{at_y(A, BR, HY):.0f},{HY}" stroke="{INK}" stroke-width="8"/>')
    for n, (x, txt) in zip((1, 2, 3), ((220, "6"), (500, "9"), (780, "12"))):
        s += badge_svg(n, x - 50, 700, 32) + f'<text x="{x + 10}" y="722" font-family="Nunito" font-weight="900" font-size="64" fill="{INK}">{txt}</text>'
    js, sfx = [], []
    if count_at:
        top = [at_y(A, p, HY) for p in (BL, C1, C2, BR)]
        bot = [BL[0], C1[0], C2[0], BR[0]]
        tris = [((A[0], A[1]), (top[i], HY), (top[j], HY)) for i in range(4) for j in range(i + 1, 4)]
        tris += [((A[0], A[1]), (bot[i], 600), (bot[j], 600)) for i in range(4) for j in range(i + 1, 4)]
        for k, tri in enumerate(tris):
            pts = " ".join(f"{x:.0f},{y:.0f}" for x, y in tri)
            s += f'<polygon id="{{sid}}-t{k}" points="{pts}" fill="rgba(232,67,43,0.45)" stroke="#C8342B" stroke-width="8" opacity="0"/>'
            s += f'<text id="{{sid}}-c{k}" x="900" y="160" text-anchor="middle" font-family="Nunito" font-weight="900" font-size="110" fill="#C8342B" opacity="0">{k + 1}</text>'
            t = f"{count_at}+{0.32 * k:.2f}"
            js += [f'tl.set("#{{sid}}-t{k}", {{opacity: 1}}, {t}); tl.set("#{{sid}}-t{k}", {{opacity: 0}}, {count_at}+{0.32 * k + 0.3:.2f});',
                   f'tl.set("#{{sid}}-c{k}", {{opacity: 1}}, {t});' + (f' tl.set("#{{sid}}-c{k}", {{opacity: 0}}, {count_at}+{0.32 * (k + 1):.2f});' if k < len(tris) - 1 else "")]
            sfx.append(["pop", t])
    return s, js, sfx


# ------------------------------------------------------------------ 6. which scale balances
def mango(x, y, r=30):
    return (f'<g transform="translate({x},{y})"><ellipse rx="{r}" ry="{r * 0.78:.0f}" fill="#F2A900" stroke="{INK}" stroke-width="5"/>'
            f'<path d="M{r * 0.3:.0f},{-r * 0.7:.0f} q12,-14 24,-6 q-10,10 -24,6z" fill="#4CAF50" stroke="{INK}" stroke-width="3"/></g>')


def apple(x, y, r=22):
    return (f'<g transform="translate({x},{y})"><circle r="{r}" fill="#E8432B" stroke="{INK}" stroke-width="5"/>'
            f'<path d="M0,{-r} v-10" stroke="{INK}" stroke-width="4"/></g>')


def balance(cx, cy, left, right, bid, w=260):
    """left/right: lists of 'm'/'a'; the beam + pans are in group bid"""
    def stack(items, x):
        out, k = "", 0
        for it in items:
            px = x - 34 + (k % 2) * 46
            py = -28 - (k // 2) * 44
            out += mango(px, py) if it == "m" else apple(px, py)
            k += 1
        return out
    return (f'<rect x="{cx - 8}" y="{cy}" width="16" height="120" fill="#8A5A2B" stroke="{INK}" stroke-width="4"/>'
            f'<rect x="{cx - 50}" y="{cy + 116}" width="100" height="16" rx="6" fill="#8A5A2B" stroke="{INK}" stroke-width="4"/>'
            f'<g id="{{sid}}-{bid}"><rect x="{cx - w / 2}" y="{cy - 8}" width="{w}" height="16" rx="8" fill="#C98A1C" stroke="{INK}" stroke-width="4"/>'
            f'<g transform="translate({cx - w / 2},{cy})"><path d="M-52,0 h104 q-8,24 -52,24 q-44,0 -52,-24z" fill="#C98A1C" stroke="{INK}" stroke-width="4"/>{stack(left, 0)}</g>'
            f'<g transform="translate({cx + w / 2},{cy})"><path d="M-52,0 h104 q-8,24 -52,24 q-44,0 -52,-24z" fill="#C98A1C" stroke="{INK}" stroke-width="4"/>{stack(right, 0)}</g></g>'
            f'<circle cx="{cx}" cy="{cy}" r="10" fill="{INK}"/>')


SCALES = {1: (["m", "a"], ["a", "a", "a", "a"], 6), 2: (["m", "m"], ["a", "a", "a", "a"], 0), 3: (["m"], ["a", "a", "a"], 5)}
SCALE_ANS = 2


def scales(tilt_at=None):
    s = (f'<text x="500" y="60" text-anchor="middle" font-family="Nunito" font-weight="900" font-size="40" fill="#1F4E5F">1 AAM = 2 SEB</text>'
         + balance(500, 160, ["m"], ["a", "a"], "rule", 300))
    xs = {1: 170, 2: 500, 3: 830}
    for n, x in xs.items():
        l, r, _ = SCALES[n]
        s += balance(x, 500, l, r, f"b{n}", 170) + badge_svg(n, x, 700, 32)
    js, sfx = [], []
    if tilt_at:
        for n, x in xs.items():
            deg = SCALES[n][2]
            if deg:
                js.append(f'tl.to("#{{sid}}-b{n}", {{rotation: {deg}, svgOrigin: "{x} 500", duration: 0.8, ease: "elastic.out(1, 0.5)"}}, {tilt_at});')
        s += (f'<text id="{{sid}}-ok" x="500" y="420" text-anchor="middle" font-family="Nunito" font-weight="900" font-size="70" fill="#2E9E4F" opacity="0">&#10003;</text>')
        js.append(f'tl.fromTo("#{{sid}}-ok", {{opacity: 0, scale: 2, svgOrigin: "500 400"}}, {{opacity: 1, scale: 1, svgOrigin: "500 400", duration: 0.3, ease: "back.out(3)"}}, {tilt_at}+0.9);')
        sfx += [["whoosh", tilt_at], ["reveal", f"{tilt_at}+0.9"]]
    return s, js, sfx


# ------------------------------------------------------------------ episode template
CAM = {"from": {"focus": [0.5, 0.5], "zoom": 1.0}, "to": {"focus": [0.5, 0.5], "zoom": 1.0}}


def picture_episode(slug, number, series_no, set_, hook, draw, q, a, answer_no, title):
    def shot_ov(**anim):
        svg, js, sfx = draw(**anim)
        return ov(chip(series_no) + panel(svg), js, sfx)
    first = {"set": set_, "cast": [], "camera": CAM, "dark": 0.15, "sfx": [["sting", 0.0]], "caption_y": 1300, "hold": 0.1,
             "hook": {"text": hook, "dur": 99}, "overlay": shot_ov(), "lines": [q]}
    anim_key = {"gears": "spin_at", "ropes": "pull_at", "key_lock": "open_at", "kites": "show_at", "triangles": "count_at", "scales": "tilt_at"}[draw.__name__]
    answer = {"set": set_, "cast": [], "camera": CAM, "dark": 0.15, "caption_y": 1300, "hold": 1.6,
              "overlay": shot_ov(**{anim_key: "@L0+0.1"}),
              "stamp": {"text": f"JAWAB: {answer_no}", "on": None, "line": 0, "after_line": True, "delay": 0.1, "y": 280, "w": 600},
              "lines": [a]}
    answer["overlay"]["html"] += share_tag()
    answer["overlay"]["js"].append('tl.fromTo("#{sid}-share", {opacity: 0, y: 30}, {opacity: 1, y: 0, duration: 0.35, ease: "back.out(2)"}, @E0+0.5);')
    return {"number": number, "part": 1, "slug": slug, "format": "picture puzzle 1/2/3 (review 2026-12-10)",
            "title": title, "handle": "@AskFoxley", "music": {"bpm": 110, "gain": 0.5}, "answer_note": f"answer {answer_no}",
            "shots": [
                first,
                {"set": set_, "cast": [], "camera": CAM, "dark": 0.15, "overlay": shot_ov(), "timer": 3, "timer_y": 1300, "hold": 0.3,
                 "cta": {"after_timer": False, "at": 0.0, "y": 280, "main": "1, 2 YA 3? COMMENT KARO!", "sub": ""}, "lines": [],
                 "sfx": [["riser", 0.0]]},
                answer,
                {"set": set_, "cast": [], "camera": CAM, "dark": 0.15, "overlay": shot_ov(), "hold": 0.5},
            ]}


EPS = {
    "pic_gears": picture_episode("pic_gears", 401, 1, "kareem_shop", "KAUNSA GEAR ISI TARAF GHOOMEGA?", gears,
        ln("Laal gear seedha ghoom raha hai. Kaunsa gear isi taraf ghoomega?", "लाल गियर सीधा घूम रहा है। कौनसा गियर इसी तरफ़ घूमेगा?",
           "The red gear turns clockwise. Which gear turns the same way?"),
        ln("Har gear agle ko ulta ghumata hai... isliye number teen!", "हर गियर अगले को उल्टा घुमाता है... इसलिए नंबर तीन!",
           "Each gear turns the next one the other way... so number three!", sfx_before="reveal"), 3, {"ur": "GEAR PAHELI", "en": "GEAR PUZZLE"}),
    "pic_ropes": picture_episode("pic_ropes", 402, 2, "desert_village", "KAUNSI RASSI BALTI UTHAYEGI?", ropes,
        ln("Kaunsi rassi kheencho to balti upar aayegi?", "कौनसी रस्सी खींचो तो बाल्टी ऊपर आएगी?", "Which rope lifts the bucket?"),
        ln("Rassi ka raasta dekho... number do!", "रस्सी का रास्ता देखो... नंबर दो!", "Follow the rope... number two!", sfx_before="reveal"), 2,
        {"ur": "RASSI PAHELI", "en": "ROPE PUZZLE"}),
    "pic_key": picture_episode("pic_key", 403, 3, "qila_gate", "KAUNSI CHAABI TAALA KHOLEGI?", key_lock,
        ln("Taale ka nishaan dekho. Kaunsi chaabi isse kholegi?", "ताले का निशान देखो। कौनसी चाबी इसे खोलेगी?", "Look at the lock's shape. Which key opens it?"),
        ln("Daante bilkul taale jaise... chaabi number ek!", "दाँते बिल्कुल ताले जैसे... चाबी नंबर एक!", "The teeth match the lock exactly... key number one!",
           sfx_before="reveal"), 1, {"ur": "CHAABI PAHELI", "en": "KEY PUZZLE"}),
    "pic_kite": picture_episode("pic_kite", 404, 4, "chhat_rooftop", "ASLI PARCHHAI KAUNSI HAI?", kites,
        ln("Is patang ki asli parchhai kaunsi hai?", "इस पतंग की असली परछाई कौनसी है?", "Which is this kite's real shadow?"),
        ln("Poonch ke teen phundne, aur usi taraf mudi... number teen!", "पूँछ के तीन फुंदने, और उसी तरफ़ मुड़ी... नंबर तीन!",
           "Three bows on the tail, bending the same way... number three!", sfx_before="reveal"), 3, {"ur": "PARCHHAI PAHELI", "en": "SHADOW PUZZLE"}),
    "pic_triangles": picture_episode("pic_triangles", 405, 5, "foxley_study", "KITNE TRIANGLE HAIN? 90% GALAT!", triangles,
        ln("Is tasveer mein kitne triangle hain?", "इस तस्वीर में कितने ट्रायंगल हैं?", "How many triangles are in this picture?"),
        ln("Upar chhe, neeche bhi chhe... kul baarah!", "ऊपर छह, नीचे भी छह... कुल बारह!", "Six on top, six below... twelve in total!",
           sfx_before="reveal"), 3, {"ur": "TRIANGLE PAHELI", "en": "TRIANGLE PUZZLE"}),
    "pic_scale": picture_episode("pic_scale", 406, 6, "gali_street", "KAUNSA TARAAZU BARABAR HAI?", scales,
        ln("Ek aam, do seb ke barabar hai. Kaunsa taraazu barabar rahega?", "एक आम, दो सेब के बराबर है। कौनसा तराज़ू बराबर रहेगा?",
           "One mango weighs as much as two apples. Which scale stays level?"),
        ln("Do aam yaani chaar seb... number do!", "दो आम यानी चार सेब... नंबर दो!", "Two mangoes equal four apples... number two!", sfx_before="reveal"), 2,
        {"ur": "TARAAZU PAHELI", "en": "SCALE PUZZLE"}),
}

for name, ep in EPS.items():
    json.dump(ep, open(os.path.join(ROOT, "episodes", f"{name}.json"), "w"), indent=2, ensure_ascii=False)
    print("wrote episodes/%s.json" % name)
