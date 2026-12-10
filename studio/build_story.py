"""Build a story episode: several shots, sets, characters, voices, captions, music.

    .venv/bin/python studio/build_story.py episodes/s001_part1.json [--no-render] [--draft]

Episode JSON (see episodes/s001_part1.json):
{
  "number": 1, "part": 1, "title": "The Stolen Painting", "handle": "@AskFoxley",
  "music": {"bpm": 92, "gain": 0.5},
  "shots": [
    {"set": "mansion_living_room",
     "cast": [{"id": "penelope", "x": 0.62, "pose": "shocked"}],        # x: 0..1 across the set
     "camera": {"from": {"focus": [0.5, 0.33], "zoom": 1.9}, "to": {"focus": "penelope", "zoom": 1.15}},
     "title": "WHO STOLE THE PAINTING?",
     "lines": [{"who": "penelope", "say": "My painting! It's gone!", "pose": "shocked", "after": "faint"}],
     "timer": 5, "lineup": ["marco", "mia", "rocky"], "stamp": {"text": "GUILTY", "on": "marco", "line": 1},
     "highlight": "door", "cta": true, "hold": 0.5, "sfx": [["sting", 0.0]], "transition": "whoosh"}
  ]
}
A line's "pose" is held while it is spoken: the talk pose lip-syncs; any other pose is a
drawn expression (use it for shouts). "after" is the pose taken when the line ends.
"""
import argparse
import math, re, json, os, random, shutil, subprocess, sys
import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "studio"))
from lipsync import mouths  # noqa: E402
from word_times import word_starts  # noqa: E402
import audio  # noqa: E402


class LineCache:
    """Locked character voices, pre-rendered by studio/render_lines.py (run it with .venv-parler)."""

    def __init__(self, lang="ur"):
        self.lang = lang

    def line(self, cid, text):
        sys.path.insert(0, os.path.join(ROOT, "studio"))
        from render_lines import cache_path, voice_for
        p = cache_path(cid, text, voice_for(cid, self.lang))
        if not os.path.exists(p):
            raise SystemExit(f"missing voice line for {cid}: {text!r}\n"
                             f"run: .venv-parler/bin/python studio/render_lines.py <episode.json>")
        self.last_path = p
        a, sr = sf.read(p, dtype="float32")
        assert sr == VSR
        n = int(0.015 * VSR)  # 15 ms fades: no clicks where a line starts or stops
        a = a.copy()
        a[:n] *= np.linspace(0, 1, n)
        a[-n:] *= np.linspace(1, 0, n)
        return a

FPS = 30
W, H = 1080, 1920
VSR = 24000
FEET_Y = 0.87          # feet line on the frame (fraction of height) at zoom 1
BASE_H = 0.34          # Foxley's standing height as a fraction of the frame
GAP, PAD_IN, PAD_OUT = 0.22, 0.25, 0.35
CAPTION_TOP = 300

# on-screen text defaults (Roman Urdu/Hindi: readable for Pakistani and Indian viewers)
TEXTS = {
    "ur": {"cta1": "1, 2 YA 3? COMMENT KARO!", "sub1": "Jawab kal aayega · follow {handle}",
           "cta2": "AAP KA JAWAB SAHI THA?", "sub2": "Roz ek naya case · follow {handle}", "clue": "SURAAG",
           "true": "SACH", "lie": "JHOOT", "banner": "RAAZ KAL KHULEGA!", "follow": "FOLLOW {handle}"},
    "en": {"cta1": "1, 2 OR 3? COMMENT NOW!", "sub1": "Answer drops tomorrow · follow {handle}",
           "cta2": "DID YOU GET IT RIGHT?", "sub2": "A new case every day · follow {handle}", "clue": "THE CLUE",
           "true": "TRUE", "lie": "LIE", "banner": "ANSWER TOMORROW!", "follow": "FOLLOW {handle}"},
}
TEXT = dict(TEXTS["ur"])
LANG = "ur"
HOOK_MIN_Y = 270   # hooks start below the TikTok tab bar / Reels header (badge sits at 196)
WORD_TIMES = True   # Whisper word timings for the captions (studio/word_times.py); --no-word-times to skip
SUBS = False   # English subtitles under the Roman Urdu captions (on by default for the Urdu version)
SUB_GAP = 240  # px from the top of a caption block to its English subtitle


def L(x):
    """pick the current language from a {"ur": ..., "en": ...} value; plain values pass through"""
    if isinstance(x, dict) and ("ur" in x or "en" in x):
        return x.get(LANG, x.get("ur", x.get("en")))
    return x


def say_text(ln):
    return ln["en"] if LANG == "en" else ln["say"]


def caption_text(ln):
    return ln["en"] if LANG == "en" else ln.get("caption", ln["say"])

_PROFILES = {}


def profile(cid):
    if cid not in _PROFILES:
        _PROFILES[cid] = json.load(open(os.path.join(ROOT, "cast", cid, "profile.json")))
    return _PROFILES[cid]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def load_rig(cid):
    return json.load(open(os.path.join(ROOT, "puppet", "cast", cid, "rig.json")))


def load_set(sid):
    p = os.path.join(ROOT, "sets", sid, "set.json")
    meta = json.load(open(p)) if os.path.exists(p) else {"size": [941, 1672], "floor_line": 0.6}
    return meta


# ---------------------------------------------------------------- voices
# ---------------------------------------------------------------- timeline
def plan(ep, voice):
    """lay every shot and line out in seconds; render the voice track"""
    t = 0.0
    shots, pieces, events = [], [], []
    for si, sh in enumerate(ep["shots"]):
        start = t
        t += PAD_IN if sh.get("lines") else 0.1
        lines = []
        for li, ln in enumerate(sh.get("lines", [])):
            a = voice.line(ln["who"], say_text(ln))
            dur = len(a) / VSR
            lines.append({**ln, "start": t, "end": t + dur, "audio": a, "wav": getattr(voice, "last_path", None)})
            if ln.get("sfx_after"):
                events.append((ln["sfx_after"], t + dur + 0.05))
            if ln.get("sfx_before"):
                events.append((ln["sfx_before"], max(t - 0.1, 0)))
            pieces.append((t, a))
            t += dur + GAP
        if sh.get("timer"):
            tstart = t
            t += sh["timer"]
            for k in range(int(sh["timer"])):
                events.append(("tick", tstart + k))
            sh = {**sh, "_timer_start": tstart}
        t += sh.get("hold", 0.0) + PAD_OUT
        hb = 30.0 / ep.get("music", {}).get("bpm", 92)
        t = math.ceil(t / hb - 1e-6) * hb   # the next shot starts on a half-beat
        for name, at in sh.get("sfx", []):
            events.append((name, start + at))
        if sh.get("transition") == "whoosh" and si > 0:
            events.append(("whoosh", max(start - 0.12, 0)))
        shots.append({**sh, "start": start, "end": t, "lines": lines})
    total = t
    track = np.zeros(int((total + 0.5) * VSR), np.float32)
    for at, a in pieces:
        i = int(at * VSR)
        track[i:i + len(a)] += a[: len(track) - i]
    return shots, track, events, total


# ---------------------------------------------------------------- html helpers
def camera_xy(focus, zoom):
    """world transform (x, y, scale) that puts focus (px) at the frame centre, clamped"""
    fx, fy = focus
    x = W / 2 - fx * zoom
    y = H * 0.5 - fy * zoom
    x = min(0, max(W - W * zoom, x))
    y = min(0, max(H - H * zoom, y))
    return round(x, 1), round(y, 1), round(zoom, 4)


def mouth_centre(cid):
    """mouth position on the puppet canvas, from the open-mouth layer"""
    from PIL import Image
    a = np.asarray(Image.open(os.path.join(ROOT, "puppet", "cast", cid, "mouth_open.png")))[..., 3]
    ys, xs = np.nonzero(a > 40)
    return float(xs.mean()), float(ys.mean())


def weather_html(sid, sh, s0, s1, add):
    """night tint (power cut) and rain, layered over the world but under the text"""
    out = ""
    if sh.get("dark"):
        out += f'<div class="dark" style="opacity:{sh["dark"]}"></div>'
    if sh.get("rain"):
        rr = random.Random(sid)
        drops = []
        for k in range(150):
            x, d, ln = rr.uniform(-60, W + 160), rr.uniform(0.35, 0.6), rr.uniform(70, 150)
            ph = rr.uniform(0, d)
            drops.append(f'<i id="{sid}-r{k}" style="left:{x:.0f}px;height:{ln:.0f}px"></i>')
            reps = int((s1 - s0) / d) + 2
            add(f'tl.fromTo("#{sid}-r{k}", {{y: -200, x: 0}}, {{y: {H+200}, x: -120, duration: {d:.2f}, ease: "none", repeat: {reps}}}, {s0 - ph:.3f});')
        out += f'<div class="rain"><b></b>{"".join(drops)}</div>'
    return out


def overlay(sh, sid, s0, s1, add, js):
    """custom drawn props for a shot (camels, doors, ...): raw HTML/SVG plus GSAP lines.
    Tokens: {sid} = this shot's id; @S/@X = shot start/end; @L<n>/@E<n> = start/end of line n.
    "world": true places it in world space (moves with the camera, coordinates = frame px at zoom 1)."""
    ov = sh["overlay"]

    def _tok(m):
        k = m.group(1)
        if k == "S": return f"{s0:.3f}"
        if k == "X": return f"{s1:.3f}"
        i = int(k[1:])
        return f'{sh["lines"][i]["start" if k[0] == "L" else "end"]:.3f}'

    def tr(x):
        return re.sub(r"@(S|X|[LE]\d+)", _tok, x.replace("{sid}", sid))
    for line in ov.get("js", []):
        add(tr(line))
    for name, when in ov.get("sfx", []):
        js.append(f'audio_{name}({eval(tr(when), {"__builtins__": {}}):.3f});')
    return tr(ov["html"])


def build_html(ep, shots, total):
    js, html = [], []
    add = js.append
    rnd = random.Random(f"story-{ep.get('number')}-{ep.get('part')}")
    vw = lambda fx: fx * W  # noqa: E731
    cap_html = []

    for si, sh in enumerate(shots):
        sid = f"s{si}"
        s0, s1 = round(sh["start"], 3), round(sh["end"], 3)
        dur = s1 - s0
        smeta = load_set(sh["set"])
        sw, shh = smeta["size"]
        kx, ky = W / sw, H / shh
        feet_y = H * sh.get("feet", FEET_Y)
        # ---- characters
        chars = {}
        ch_html = []
        for ci, c in enumerate(sh.get("cast", [])):
            rig = load_rig(c["id"])
            CW, CH = rig["canvas"]
            target = H * BASE_H * rig["height"] * c.get("scale", 1.0)
            s = target / rig["figure_height"]
            cx = vw(c["x"])
            left, top = cx - CW * s / 2, feet_y - CH * s
            face = c.get("face")
            flip = face is not None and rig["facing"] not in ("front", face)
            eid = f"{sid}c{ci}"
            chars[c["id"]] = {"eid": eid, "rig": rig, "head": (cx, feet_y - target * 0.82), "top": feet_y - target,
                              "pose": c.get("pose", rig["talk_pose"]), "s": s}
            layers = "".join(f'<img id="{eid}-p-{p}" class="part" src="cast/{c["id"]}/pose_{p}.png" alt="">' for p in rig["poses"])
            layers += "".join(f'<img id="{eid}-m-{m}" class="part" src="cast/{c["id"]}/mouth_{m}.png" alt="">' for m in rig["mouth"]["shapes"])
            layers += "".join(f'<img id="{eid}-b-{p}" class="part" src="cast/{c["id"]}/blink_{p}.png" alt="">' for p in rig.get("blink", []))
            if c.get("prop") == "kheer":
                mx, my = mouth_centre(c["id"])
                # a small smear of kheer on one side of the moustache, a drip and a raisin
                layers += (f'<svg class="prop" viewBox="0 0 {CW} {CH}" preserveAspectRatio="none">'
                           f'<path d="M{mx+2},{my-24} q7,-5 15,-1 q6,3 3,8 q-3,5 -9,3 q-5,4 -9,0 q-4,-4 0,-10z" fill="#FFF4DA" stroke="#C9B48A" stroke-width="1.2"/>'
                           f'<path d="M{mx+9},{my-15} q2,5 0,9 q-3,2 -3,-2 q0,-4 3,-7z" fill="#FFF4DA" stroke="#C9B48A" stroke-width="1"/>'
                           f'<ellipse cx="{mx+13}" cy="{my-21}" rx="2.6" ry="3.4" fill="#5A2E14"/>'
                           f'<circle cx="{mx-6}" cy="{my-20}" r="1.8" fill="#FFF4DA"/></svg>')
            ch_html.append(
                f'<div class="ch" style="left:{left:.1f}px;top:{top:.1f}px;width:{CW*s:.1f}px;height:{CH*s:.1f}px;z-index:{10+ci}">'
                f'<div class="shadow"></div>'
                f'<div class="fl{" flip" if flip else ""}"><div id="{eid}-br" class="br"><div id="{eid}-sq" class="sq">{layers}</div></div></div></div>')
            # idle life: breathing + sway, seeded and out of phase
            per = rnd.uniform(2.2, 3.2)
            add(f'tl.fromTo("#{eid}-br", {{scaleY: 1}}, {{scaleY: 1.014, duration: {per/2:.2f}, ease: "sine.inOut", yoyo: true, repeat: {int(dur/per*2)+2}}}, {s0});')
            sw_per = rnd.uniform(3.2, 4.6)
            amp = rnd.uniform(0.5, 0.9)
            add(f'tl.fromTo("#{eid}-br", {{rotation: {-amp:.2f}}}, {{rotation: {amp:.2f}, duration: {sw_per/2:.2f}, ease: "sine.inOut", yoyo: true, repeat: {int(dur/sw_per*2)+2}}}, {s0});')
        # ---- per-frame pose/mouth state for each character in this shot
        n0, n1 = int(s0 * FPS), int(s1 * FPS)
        for cid, info in chars.items():
            rig = info["rig"]
            pose = [info["pose"]] * (n1 - n0)
            mouth = ["none"] * (n1 - n0)
            for ln in sh["lines"]:
                if ln["who"] != cid:
                    continue
                a, b = int(ln["start"] * FPS) - n0, int(ln["end"] * FPS) - n0
                lp = ln.get("pose", rig["talk_pose"])
                for f in range(a, min(b, len(pose))):
                    pose[f] = lp
                if lp == rig["talk_pose"]:
                    ms = mouths(ln["audio"], VSR, FPS)
                    shapes = rig["mouth"]["shapes"]
                    for k, m in enumerate(ms):
                        if a + k >= len(mouth):
                            break
                        if m is None or m == "A":
                            continue
                        if shapes == ["open"]:
                            mouth[a + k] = "open"
                        else:
                            mouth[a + k] = {"D": "wide", "C": "medium", "E": "medium"}.get(m, "small")
                after = ln.get("after")
                if after:
                    for f in range(min(b, len(pose)), len(pose)):
                        pose[f] = after
            eid = info["eid"]
            prev_p, prev_m = None, "none"
            for f in range(len(pose)):
                t = round((n0 + f) / FPS, 4)
                if pose[f] != prev_p:
                    if prev_p:
                        add(f'tl.set("#{eid}-p-{prev_p}", {{opacity: 0}}, {t});')
                        add(f'tl.fromTo("#{eid}-sq", {{scaleY: 0.965, scaleX: 1.02}}, {{scaleY: 1, scaleX: 1, duration: 0.22, ease: "back.out(3)", immediateRender: false}}, {t});')
                    add(f'tl.set("#{eid}-p-{pose[f]}", {{opacity: 1}}, {t});')
                    prev_p = pose[f]
                if mouth[f] != prev_m:
                    if prev_m != "none":
                        add(f'tl.set("#{eid}-m-{prev_m}", {{opacity: 0}}, {t});')
                    if mouth[f] != "none":
                        add(f'tl.set("#{eid}-m-{mouth[f]}", {{opacity: 1}}, {t});')
                    prev_m = mouth[f]
            if prev_m != "none":
                add(f'tl.set("#{eid}-m-{prev_m}", {{opacity: 0}}, {s1});')
            # blinks: every 2.5-4.5 s, 0.13 s long, only while a pose that has a blink layer is showing
            bl = set(rig.get("blink", []))
            if bl:
                tb = s0 + rnd.uniform(0.5, 1.8)
                while tb < s1 - 0.4:
                    f = int((tb - s0) * FPS)
                    f2 = min(f + 4, len(pose) - 1)
                    if 0 <= f < len(pose) and pose[f] in bl and pose[f2] == pose[f]:
                        add(f'tl.set("#{eid}-b-{pose[f]}", {{opacity: 1}}, {tb:.3f}); tl.set("#{eid}-b-{pose[f]}", {{opacity: 0}}, {tb + 0.13:.3f});')
                    tb += rnd.uniform(2.5, 4.5)

        # ---- set signs (text drawn in code so it is always spelled right)
        sign_html = []
        for key, sg in smeta.get("signs", {}).items():
            sg = dict(sg)
            if key in sh.get("signs", {}):
                sg["text"] = L(sh["signs"][key])
            if not sg.get("text"):
                continue
            x0, y0, x1, y1 = sg["box"]
            if key == "facade":
                y0 = y0 + (y1 - y0) * 0.3
            bw, bh = (x1 - x0) * kx, (y1 - y0) * ky
            words = sg["text"].split()
            lines_txt = [sg["text"]] if len(words) <= 2 else [" ".join(words[:2]), " ".join(words[2:])]
            fs = min(bh / (len(lines_txt) * 1.25), bw * 0.9 / (max(len(t) for t in lines_txt) * 0.72))
            col = "#1F4E3A" if key == "facade" else "#B3261E"
            sign_html.append(f'<div id="{sid}-sign-{key}" class="sign" style="left:{x0*kx:.1f}px;top:{y0*ky:.1f}px;width:{bw:.1f}px;height:{bh:.1f}px;'
                             f'font-size:{fs:.1f}px;color:{col}">{"<br>".join(esc(t) for t in lines_txt)}</div>')
        if sh.get("highlight"):
            hk = sh["highlight"]
            x0, y0, x1, y1 = smeta["signs"][hk]["box"]
            pad = 14
            sign_html.append(f'<div id="{sid}-hl" class="hl" style="left:{x0*kx-pad:.1f}px;top:{y0*ky-pad:.1f}px;width:{(x1-x0)*kx+2*pad:.1f}px;height:{(y1-y0)*ky+2*pad:.1f}px"></div>')
            hl_at = s0 + sh.get("highlight_at", 0.3)
            add(f'tl.fromTo("#{sid}-hl", {{opacity: 0, scale: 1.4}}, {{opacity: 1, scale: 1, duration: 0.35, ease: "back.out(2)"}}, {hl_at:.3f});')
            add(f'tl.to("#{sid}-hl", {{scale: 1.06, duration: 0.4, ease: "sine.inOut", yoyo: true, repeat: {max(int((s1-hl_at)/0.4)-1, 1)}}}, {hl_at+0.35:.3f});')

        # ---- camera
        def resolve(spec):
            fc = spec.get("focus", [0.5, 0.5])
            if isinstance(fc, str):
                if fc.startswith("sign:"):
                    x0, y0, x1, y1 = smeta["signs"][fc[5:]]["box"]
                    fc_px = ((x0 + x1) / 2 * kx, (y0 + y1) / 2 * ky)
                elif fc == "group":
                    xs = [v["head"][0] for v in chars.values()]
                    fc_px = ((min(xs) + max(xs)) / 2, min(v["head"][1] for v in chars.values()) + 150)
                else:
                    fc_px = chars[fc]["head"]
                    fc_px = (fc_px[0], fc_px[1] + 120)
            else:
                fc_px = (fc[0] * W, fc[1] * H)
            return camera_xy(fc_px, spec.get("zoom", 1.0))
        cam = sh.get("camera", {"from": {"zoom": 1.0}, "to": {"zoom": 1.06}})
        x0c, y0c, z0 = resolve(cam.get("from", {"zoom": 1.0}))
        x1c, y1c, z1 = resolve(cam.get("to", cam.get("from", {"zoom": 1.0})))
        add(f'tl.fromTo("#{sid}-w", {{x: {x0c}, y: {y0c}, scale: {z0}}}, {{x: {x1c}, y: {y1c}, scale: {z1}, duration: {cam.get("dur", dur):.3f}, ease: "{cam.get("ease", "sine.inOut")}", immediateRender: false}}, {s0});')
        add(f'tl.set("#{sid}-w", {{x: {x0c}, y: {y0c}, scale: {z0}}}, {s0});')
        # badges and line-up numbers ride a second world layer above the night tint and rain, so they stay bright
        add(f'tl.fromTo("#{sid}-w2", {{x: {x0c}, y: {y0c}, scale: {z0}}}, {{x: {x1c}, y: {y1c}, scale: {z1}, duration: {cam.get("dur", dur):.3f}, ease: "{cam.get("ease", "sine.inOut")}", immediateRender: false}}, {s0});')
        add(f'tl.set("#{sid}-w2", {{x: {x0c}, y: {y0c}, scale: {z0}}}, {s0});')

        # ---- lineup numbers
        lu_html = []
        # numbers: a line-up (1, 2, 3 in order) or a "num" on single cast members (alibi close-ups)
        numbered = [(cid, k + 1) for k, cid in enumerate(sh.get("lineup", []))]
        numbered += [(c["id"], c["num"]) for c in sh.get("cast", []) if c.get("num")]
        lu_at = sh.get("lineup_at", 0.35)
        for k, (cid, n) in enumerate(numbered):
            hx, _ = chars[cid]["head"]
            ty = chars[cid]["top"] - 120
            lu_html.append(f'<div id="{sid}-n{k}" class="num" style="left:{hx-60:.1f}px;top:{ty:.1f}px">{n}</div>')
            if lu_at <= 0:   # already there on the first frame (hook shots)
                add(f'tl.set("#{sid}-n{k}", {{opacity: 1}}, {s0});')
            else:
                add(f'tl.fromTo("#{sid}-n{k}", {{opacity: 0, scale: 0.3}}, {{opacity: 1, scale: 1, duration: 0.3, ease: "back.out(3)"}}, {s0 + lu_at + 0.25*k:.3f});')
                js.append(f'audio_pop({s0 + lu_at + 0.25*k:.3f});')

        # ---- stamp on a character
        st_html = ""
        stamp_overlay = ""
        if sh.get("stamp"):
            stp = sh["stamp"]
            on = chars.get(stp.get("on")) or {"head": (W / 2, H / 2)}   # a stamp needs no character (prop-only shots)
            at = (sh["lines"][stp["line"]]["end" if stp.get("after_line") else "start"] + stp.get("delay", 0.0)) if "line" in stp else s0 + stp.get("at", 0.5)
            hx, hy = on["head"]
            sw_ = stp.get("w", 460)
            stamp_overlay = f'<div id="{sid}-stamp" class="stamp" style="left:{(W-sw_)/2:.0f}px;top:{stp.get("y", 1240)}px;width:{sw_}px">{esc(L(stp["text"]))}</div>'
            add(f'tl.fromTo("#{sid}-stamp", {{opacity: 0, scale: 2.6, rotation: -24}}, {{opacity: 1, scale: 1, rotation: -11, duration: 0.25, ease: "power4.in"}}, {at:.3f});')
            add(f'tl.fromTo("#{sid}-k", {{scale: 1.05}}, {{scale: 1, duration: 0.35, ease: "power3.out", immediateRender: false}}, {at+0.25:.3f});')
            js.append(f'audio_stamp({at+0.22:.3f});')

        # ---- alibi verdicts: a green "true" or red "lie" badge above a suspect's head
        for vi, v in enumerate(sh.get("verdicts", [])):
            on = chars[v["on"]]
            hx, _ = on["head"]
            ok = v.get("ok", True)
            ln_ = sh["lines"][v.get("line", -1)]
            at = ln_["end"] + v.get("at", -0.6)
            icon = ('<svg viewBox="0 0 40 40"><path d="M8 21 l8 8 l16 -18" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>' if ok else
                    '<svg viewBox="0 0 40 40"><path d="M10 10 L30 30 M30 10 L10 30" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round"/></svg>')
            label = L(v.get("text")) or TEXT["true" if ok else "lie"]
            st_html += (f'<div id="{sid}-v{vi}" class="verdict {"vok" if ok else "vno"}" style="left:{hx-190:.1f}px;top:{on["top"]-v.get("lift", 150):.1f}px">'
                        f'{icon}<span>{esc(label)}</span></div>')
            add(f'tl.fromTo("#{sid}-v{vi}", {{opacity: 0, scale: 2.2, rotation: {-14 if ok else 14}}}, {{opacity: 1, scale: 1, rotation: {-4 if ok else 4}, duration: 0.28, ease: "back.out(2.4)"}}, {at:.3f});')
            js.append(f'audio_{"pop" if ok else "stamp"}({at+0.05:.3f});')

        if sh.get("overlay", {}).get("world"):
            st_html += f'<div style="position:absolute;inset:0">{overlay(sh, sid, s0, s1, add, js)}</div>'
        bg = f'<img class="bg" src="sets/{sh["set"]}.png" alt="">'
        html.append(f'<div id="{sid}" class="shot"><div id="{sid}-k" class="shake"><div id="{sid}-w" class="world">{bg}{"".join(sign_html)}{"".join(ch_html)}</div>{weather_html(sid, sh, s0, s1, add)}'
                    f'<div id="{sid}-w2" class="world" style="z-index:45">{"".join(lu_html)}{st_html}</div></div></div>')
        add(f'tl.set("#{sid}", {{opacity: 1}}, {s0}); tl.set("#{sid}", {{opacity: 0}}, {s1});')
        if stamp_overlay:
            html.append(stamp_overlay)
            add(f'tl.set("#{sid}-stamp", {{opacity: 0}}, {s1});')

        # ---- frame overlays: title, timer, cta, answer
        if sh.get("overlay") and not sh["overlay"].get("world"):
            ov_html = overlay(sh, sid, s0, s1, add, js)
            html.append(f'<div id="{sid}-ov" class="ov">{ov_html}</div>')
            add(f'tl.set("#{sid}-ov", {{opacity: 1}}, {s0}); tl.set("#{sid}-ov", {{opacity: 0}}, {s1});')
        if sh.get("hook"):
            # the scroll-stopper: big text that is on screen from the very first frame of the shot
            hk = sh["hook"]
            hy = f' style="top:{max(hk.get("y", 270), HOOK_MIN_Y)}px"'
            sub = f'<div class="hsub">{esc(L(hk["sub"]))}</div>' if hk.get("sub") else ""
            html.append(f'<div id="{sid}-hook" class="hook"{hy}><div class="hmain">{esc(L(hk["text"]))}</div>{sub}</div>')
            add(f'tl.set("#{sid}-hook", {{opacity: 1}}, {s0});')
            add(f'tl.fromTo("#{sid}-hook", {{scale: 1}}, {{scale: 1.05, duration: 0.4, ease: "sine.inOut", yoyo: true, repeat: 3}}, {s0 + 0.05:.3f});')
            add(f'tl.set("#{sid}-hook", {{opacity: 0}}, {min(s0 + hk.get("dur", dur), s1):.3f});')
        if sh.get("card"):
            # a prop the viewer can read (ticket, note, receipt); "mark" circles one row in red
            cd = sh["card"]
            rows = "".join(f'<div class="crow" id="{sid}-cr{i}"><span>{esc(L(r[0]))}</span><b>{esc(L(r[1]))}</b></div>' for i, r in enumerate(cd["rows"]))
            html.append(f'<div id="{sid}-card" class="card" style="top:{cd.get("y", 1080)}px;transform:rotate({cd.get("rot", -4)}deg)">'
                        f'<div class="ctitle">{esc(L(cd["title"]))}</div>{rows}'
                        + (f'<div id="{sid}-mark" class="mark" style="top:{cd.get("mark_top", 0)}px"></div>' if "mark" in cd else "") + '</div>')
            ln_ = sh["lines"][cd["line"]] if "line" in cd else None
            ca = (ln_["start"] if ln_ else s0) + cd.get("at", 0.0)
            if cd.get("at", 0.0) < 0 or (not ln_ and cd.get("at", 0) == 0):
                add(f'tl.set("#{sid}-card", {{opacity: 1}}, {s0});')
            else:
                add(f'tl.fromTo("#{sid}-card", {{opacity: 0, y: 260, rotation: 12}}, {{opacity: 1, y: 0, rotation: {cd.get("rot", -4)}, duration: 0.4, ease: "back.out(1.8)"}}, {ca:.3f});')
                js.append(f'audio_whoosh({ca:.3f});')
            if "mark" in cd:
                ma = (sh["lines"][cd["mark_line"]]["start"] if "mark_line" in cd else s0) + cd.get("mark_at", 0.5)
                add(f'tl.fromTo("#{sid}-mark", {{opacity: 0, scale: 1.6}}, {{opacity: 1, scale: 1, duration: 0.3, ease: "back.out(2)"}}, {ma:.3f});')
                js.append(f'audio_pop({ma:.3f});')
            add(f'tl.set("#{sid}-card", {{opacity: 0}}, {s1});')
        if sh.get("title"):
            html.append(f'<div id="{sid}-title" class="title"><span>{esc(L(sh["title"]))}</span></div>')
            ta = s0 + sh.get("title_at", 0.1)
            add(f'tl.fromTo("#{sid}-title", {{opacity: 0, scale: 0.5}}, {{opacity: 1, scale: 1, duration: 0.35, ease: "back.out(2.2)"}}, {ta:.3f});')
            add(f'tl.to("#{sid}-title", {{opacity: 0, duration: 0.25}}, {min(ta + sh.get("title_dur", 2.6), s1 - 0.05):.3f});')
        if sh.get("timer"):
            secs = int(sh["timer"])
            t0 = sh["_timer_start"]
            digits = "".join(f'<div id="{sid}-tn{k}" class="tnum">{secs-k}</div>' for k in range(secs))
            ty_ = f' style="top:{sh["timer_y"]}px"' if sh.get("timer_y") else ""
            html.append(f'<div id="{sid}-timer" class="timer"{ty_}><div class="badge">{digits}</div><div class="bar"><div id="{sid}-fill" class="fill"></div></div></div>')
            add(f'tl.fromTo("#{sid}-timer", {{opacity: 0, y: -30}}, {{opacity: 1, y: 0, duration: 0.3, ease: "back.out(2)"}}, {t0:.3f});')
            add(f'tl.fromTo("#{sid}-fill", {{scaleX: 1}}, {{scaleX: 0, duration: {secs}, ease: "none"}}, {t0:.3f});')
            for k in range(secs):
                add(f'tl.set("#{sid}-tn{k}", {{opacity: 1}}, {t0+k:.3f}); tl.fromTo("#{sid}-tn{k}", {{scale: 1.4}}, {{scale: 1, duration: 0.3, ease: "back.out(3)"}}, {t0+k:.3f}); tl.set("#{sid}-tn{k}", {{opacity: 0}}, {t0+k+1:.3f});')
            add(f'tl.to("#{sid}-timer", {{opacity: 0, duration: 0.2}}, {t0+secs:.3f});')
        if sh.get("cta"):
            c = sh["cta"] if isinstance(sh["cta"], dict) else {}
            main = L(c.get("main")) or (TEXT["cta1"] if ep.get("part", 1) == 1 else TEXT["cta2"])
            sub = L(c["sub"]) if "sub" in c else ((TEXT["sub1"] if ep.get("part", 1) == 1 else TEXT["sub2"]).format(handle=ep.get("handle", "@AskFoxley")))
            cy = f' style="top:{c["y"]}px"' if "y" in c else ""
            csub = f'<div class="csub">{esc(sub)}</div>' if sub.strip() else ""
            html.append(f'<div id="{sid}-cta" class="cta"{cy}><div class="cmain">{esc(main)}</div>{csub}</div>')
            ca = (sh["_timer_start"] + sh["timer"]) if c.get("after_timer") and sh.get("timer") else s0 + c.get("at", 0.3)
            add(f'tl.fromTo("#{sid}-cta", {{opacity: 0, scale: 0.6}}, {{opacity: 1, scale: 1, duration: 0.35, ease: "back.out(2.2)"}}, {ca:.3f});')
            if si < len(shots) - 1:
                add(f'tl.set("#{sid}-cta", {{opacity: 0}}, {s1});')
        if sh.get("banner"):
            # Part 1 end card: a big "answer tomorrow" banner and a pulsing follow button
            b = sh["banner"]
            by = f' style="top:{b["y"]}px"' if "y" in b else ""
            sub = (L(b.get("sub")) or TEXT["follow"]).format(handle=ep.get("handle", "@AskFoxley"))
            html.append(f'<div id="{sid}-ban" class="banner"{by}><div class="bmain">{esc(L(b.get("text")) or TEXT["banner"])}'
                        + (f'<div class="ben">{esc(TEXTS["en"]["banner"])}</div>' if SUBS else "") + '</div>'
                        f'<div><div id="{sid}-fol" class="bfol">{esc(sub)}</div></div></div>')
            ba = s0 + b.get("at", 0.2)
            add(f'tl.fromTo("#{sid}-ban", {{opacity: 0, scale: 2.4, rotation: -8}}, {{opacity: 1, scale: 1, rotation: -3, duration: 0.3, ease: "power4.in"}}, {ba:.3f});')
            add(f'tl.fromTo("#{sid}-k", {{scale: 1.04}}, {{scale: 1, duration: 0.35, ease: "power3.out", immediateRender: false}}, {ba+0.3:.3f});')
            js.append(f'audio_stamp({ba+0.27:.3f});')
            add(f'tl.fromTo("#{sid}-fol", {{opacity: 0, scale: 0.4}}, {{opacity: 1, scale: 1, duration: 0.3, ease: "back.out(3)"}}, {ba+0.7:.3f});')
            js.append(f'audio_pop({ba+0.7:.3f});')
            add(f'tl.to("#{sid}-fol", {{scale: 1.08, duration: 0.45, ease: "sine.inOut", yoyo: true, repeat: {max(int((s1-ba-1.0)/0.45), 1)}}}, {ba+1.0:.3f});')
            if si < len(shots) - 1:
                add(f'tl.set("#{sid}-ban", {{opacity: 0}}, {s1});')
        if sh.get("answer"):
            a = sh["answer"]
            ay = f' style="top:{a["y"]}px"' if "y" in a else ""
            html.append(f'<div id="{sid}-ans" class="ans"{ay}><div class="alab">{esc(L(a.get("label", TEXT["clue"])))}</div><div class="atext">{esc(L(a["text"]))}</div>'
                        + (f'<div class="aen">{esc(a["text"]["en"])}</div>' if SUBS and isinstance(a["text"], dict) and a["text"].get("en") else "") + '</div>')
            aa = s0 + a.get("at", 0.3)
            add(f'tl.fromTo("#{sid}-ans", {{opacity: 0, y: -40}}, {{opacity: 1, y: 0, duration: 0.35, ease: "back.out(2)"}}, {aa:.3f});')
            add(f'tl.set("#{sid}-ans", {{opacity: 0}}, {s1});')

        # ---- captions: phrase by phrase, the current word highlighted
        for li, ln in enumerate(sh["lines"]):
            words = caption_text(ln).split()
            weights = np.array([len(w) + 2 for w in words], float)
            span = (ln["end"] - ln["start"]) * 0.96
            starts = ln["start"] + np.concatenate([[0], np.cumsum(weights)[:-1]]) / weights.sum() * span
            if WORD_TIMES and ln.get("wav"):
                ws = word_starts(ln["wav"], say_text(ln), words, "en" if LANG == "en" else "hi", ln["end"] - ln["start"])
                if ws and len(ws) == len(words):
                    starts = ln["start"] + np.array(ws)
            chunks, cur = [], []
            for wi, w in enumerate(words):
                cur.append(wi)
                if len(cur) >= 4 or w.endswith((".", "!", "?", ",")) and len(cur) >= 2:
                    chunks.append(cur)
                    cur = []
            if cur:
                chunks.append(cur)
            prof = profile(ln["who"])
            col = prof.get("accent", "#E8762B")
            name = prof.get("label", prof["name"].upper())
            if SUBS and ln.get("en"):
                # the whole English sentence for the line, under the word-by-word Roman Urdu
                top = sh.get("caption_y", CAPTION_TOP) + SUB_GAP
                eid_ = f"{sid}l{li}en"
                cap_html.append(f'<div id="{eid_}" class="sub" style="top:{top}px"><span>{esc(ln["en"])}</span></div>')
                add(f'tl.set("#{eid_}", {{opacity: 1}}, {ln["start"]:.3f}); tl.set("#{eid_}", {{opacity: 0}}, {ln["end"] + 0.15:.3f});')
            for ki, ch in enumerate(chunks):
                cid = f"{sid}l{li}k{ki}"
                spans = "".join(f'<span id="{cid}w{wi}" class="w">{esc(words[wi])}</span> ' for wi in ch)
                cy_style = f' style="top:{sh["caption_y"]}px"' if sh.get("caption_y") else ""
                cap_html.append(f'<div id="{cid}" class="cap"{cy_style}><div class="who" style="background:{col}">{esc(name)}</div><div class="ctext">{spans}</div></div>')
                c_on = starts[ch[0]]
                c_off = starts[chunks[ki + 1][0]] if ki + 1 < len(chunks) else ln["end"] + 0.15
                add(f'tl.set("#{cid}", {{opacity: 1}}, {c_on:.3f}); tl.set("#{cid}", {{opacity: 0}}, {c_off:.3f});')
                for wi in ch:
                    add(f'tl.set("#{cid}w{wi}", {{color: "#FFD23F"}}, {starts[wi]:.3f});')
                    if wi + 1 < len(words) and wi != ch[-1]:
                        add(f'tl.set("#{cid}w{wi}", {{color: "#FFFFFF"}}, {starts[wi+1]:.3f});')

    body = "\n".join(html + cap_html + ['<div class="badge-wm"><img src="avatar.png" alt=""><span>@AskFoxley</span></div>'])
    tl_js = "\n      ".join(x for x in js if not x.startswith("audio_"))
    return f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="vendor/gsap.min.js"></script>
    <style>
      :root {{ --ink: #2B2B2B; --teal: #1F4E5F; --orange: #E8762B; --mustard: #F2B134; --red: #C8342B; }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #1b1b1b; }}
      #root {{ position: relative; width: 100%; height: 100%; font-family: "Nunito", sans-serif; overflow: hidden; }}
      .shot {{ position: absolute; inset: 0; opacity: 0; overflow: hidden; }}
      .shake {{ position: absolute; inset: 0; transform-origin: 50% 45%; }}
      .dark {{ position: absolute; inset: 0; background: #070B24; pointer-events: none; z-index: 40; }}
      .rain {{ position: absolute; inset: 0; overflow: hidden; z-index: 41; pointer-events: none; }}
      .rain i {{ position: absolute; top: 0; width: 4px; background: linear-gradient(rgba(210,225,255,0), rgba(225,235,255,0.95));
                 transform: rotate(14deg); border-radius: 2px; }}
      .rain b {{ position: absolute; inset: 0; background: rgba(40,60,110,0.22); }}
      .prop {{ position: absolute; left: 0; top: 0; width: 100%; height: 100%; overflow: visible; }}
      .world {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; transform-origin: 0 0; }}
      .bg {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; object-fit: cover; }}
      .ch {{ position: absolute; }}
      .shadow {{ position: absolute; left: 18%; right: 18%; bottom: -16px; height: 34px; border-radius: 50%;
                 background: radial-gradient(closest-side, rgba(20,12,4,0.42), rgba(20,12,4,0)); }}
      .badge-wm {{ position: absolute; left: 28px; top: 196px; display: flex; align-items: center; gap: 10px; z-index: 96; opacity: 0.9;
                   background: rgba(20,24,40,0.55); border-radius: 40px; padding: 5px 18px 5px 5px; }}
      .badge-wm img {{ width: 58px; height: 58px; border-radius: 50%; border: 3px solid #fff; }}
      .badge-wm span {{ color: #fff; font-weight: 900; font-size: 28px; letter-spacing: 0.02em; }}
      .fl, .br, .sq {{ position: absolute; inset: 0; }}
      .fl.flip {{ transform: scaleX(-1); }}
      .br, .sq {{ transform-origin: 50% 100%; }}
      .part {{ position: absolute; left: 0; top: 0; width: 100%; height: 100%; opacity: 0; }}
      .sign {{ position: absolute; display: flex; align-items: center; justify-content: center; text-align: center;
               font-weight: 900; line-height: 1.12; letter-spacing: 0.02em; white-space: nowrap; }}
      .hl {{ position: absolute; border: 8px solid #FFD23F; border-radius: 18px; box-shadow: 0 0 0 6px rgba(0,0,0,0.35); opacity: 0; }}
      .num {{ position: absolute; width: 120px; height: 120px; border-radius: 50%; background: var(--mustard); border: 8px solid var(--ink);
              display: flex; align-items: center; justify-content: center; font-weight: 900; font-size: 70px; color: var(--ink); opacity: 0; z-index: 50; }}
      .stamp {{ position: absolute; width: 460px; padding: 12px 0; text-align: center; border: 12px solid var(--red); border-radius: 22px;
                color: var(--red); font-weight: 900; font-size: 92px; letter-spacing: 0.06em; background: rgba(255,255,255,0.85); opacity: 0; z-index: 88; }}
      .title {{ position: absolute; left: 40px; right: 40px; top: {700 if SUBS else 560}px; text-align: center; opacity: 0; z-index: 80; }}
      .title span {{ display: inline-block; background: var(--red); color: #fff; font-weight: 900; font-size: {68 if SUBS else 84}px; line-height: 1.05;
                     padding: 22px 34px; border-radius: 30px; border: 9px solid var(--ink); box-shadow: 0 14px 0 var(--ink); }}
      .timer {{ position: absolute; left: 120px; right: 120px; top: 620px; display: flex; align-items: center; gap: 22px; opacity: 0; z-index: 80; }}
      .badge {{ position: relative; width: 140px; height: 140px; flex: none; border-radius: 50%; background: var(--red); border: 8px solid var(--ink); }}
      .tnum {{ position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: #fff; font-weight: 900; font-size: 82px; opacity: 0; }}
      .bar {{ flex: 1; height: 48px; border: 8px solid var(--ink); border-radius: 30px; background: #fff; overflow: hidden; }}
      .fill {{ width: 100%; height: 100%; background: linear-gradient(90deg, var(--orange), var(--mustard)); transform-origin: 0 50%; }}
      .cta {{ position: absolute; left: 70px; right: 70px; top: 560px; text-align: center; opacity: 0; z-index: 85; }}
      .cmain {{ display: inline-block; background: var(--orange); color: #fff; font-weight: 900; font-size: 66px; padding: 18px 36px;
                border-radius: 28px; border: 8px solid var(--ink); box-shadow: 0 10px 0 var(--ink); }}
      .csub {{ display: inline-block; margin-top: 18px; background: rgba(255,250,240,0.95); color: var(--ink); font-weight: 800; font-size: 34px;
               padding: 8px 24px; border-radius: 30px; border: 5px solid var(--ink); }}
      .verdict {{ position: absolute; width: 380px; display: flex; align-items: center; justify-content: center; gap: 14px; padding: 14px 0;
                  border: 8px solid var(--ink); border-radius: 26px; box-shadow: 0 9px 0 var(--ink); color: #fff; font-weight: 900; font-size: 64px;
                  letter-spacing: 0.04em; opacity: 0; z-index: 60; }}
      .verdict svg {{ width: 62px; height: 62px; }}
      .vok {{ background: #2E9E4F; }}
      .vno {{ background: var(--red); }}
      .banner {{ position: absolute; left: 50px; right: 50px; top: 520px; text-align: center; opacity: 0; z-index: 86; }}
      .bmain {{ display: inline-block; background: var(--red); color: #fff; font-weight: 900; font-size: 104px; line-height: 1.02; padding: 26px 40px;
                border-radius: 34px; border: 10px solid var(--ink); box-shadow: 0 16px 0 var(--ink); }}
      .bfol {{ display: inline-block; margin-top: 34px; background: var(--teal); color: #fff; font-weight: 900; font-size: 56px; padding: 16px 40px;
               border-radius: 60px; border: 8px solid var(--ink); box-shadow: 0 10px 0 var(--ink); opacity: 0; }}
      .ov {{ position: absolute; inset: 0; opacity: 0; z-index: 83; pointer-events: none; }}
      .hook {{ position: absolute; left: 40px; right: 40px; top: 700px; text-align: center; opacity: 0; z-index: 87; }}
      .hmain {{ display: inline-block; background: #FFD23F; color: var(--ink); font-weight: 900; font-size: 74px; line-height: 1.05;
                padding: 18px 30px 22px; border-radius: 28px; border: 9px solid var(--ink); box-shadow: 0 12px 0 var(--ink); transform: rotate(-2deg); }}
      .hsub {{ display: inline-block; margin-top: 22px; background: var(--red); color: #fff; font-weight: 900; font-size: 52px; padding: 10px 28px;
               border-radius: 22px; border: 7px solid var(--ink); }}
      .card {{ position: absolute; left: 150px; width: 780px; background: #FFF8E6; border: 8px solid var(--ink); border-radius: 26px;
               box-shadow: 0 14px 0 var(--ink); padding: 22px 34px 26px; opacity: 0; z-index: 84; }}
      .ctitle {{ font-weight: 900; font-size: 44px; letter-spacing: 0.12em; color: #fff; background: var(--teal); border-radius: 14px;
                 text-align: center; padding: 6px 0 8px; margin-bottom: 14px; }}
      .crow {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 4px dashed #C9B48A; padding: 10px 4px; }}
      .crow span {{ font-weight: 800; font-size: 36px; color: #7A6A4A; letter-spacing: 0.06em; }}
      .crow b {{ font-weight: 900; font-size: 50px; color: var(--ink); }}
      .mark {{ position: absolute; left: 10px; right: 10px; height: 96px; border: 9px solid var(--red); border-radius: 50%; opacity: 0; }}
      .ans {{ position: absolute; left: 70px; right: 70px; top: 520px; background: var(--mustard); border: 8px solid var(--ink); border-radius: 36px;
              box-shadow: 0 12px 0 var(--ink); padding: 20px 34px 28px; text-align: center; opacity: 0; z-index: 85; }}
      .alab {{ font-weight: 900; font-size: 34px; letter-spacing: 0.14em; color: var(--teal); }}
      .aen {{ font-weight: 800; font-size: 36px; line-height: 1.15; color: var(--teal); margin-top: 6px; }}
      .ben {{ font-size: 40px; font-weight: 800; letter-spacing: 0.04em; margin-top: 8px; color: #FFE9A8; }}
      .sub {{ position: absolute; left: 70px; right: 70px; text-align: center; opacity: 0; z-index: 90; }}
      .sub span {{ display: inline; background: rgba(15,18,30,0.78); color: #fff; font-weight: 800; font-size: 40px; line-height: 1.5;
                   padding: 4px 14px; border-radius: 10px; -webkit-box-decoration-break: clone; box-decoration-break: clone; }}
      .atext {{ font-weight: 900; font-size: 58px; line-height: 1.12; color: var(--ink); }}
      .cap {{ position: absolute; left: 50px; right: 50px; top: {CAPTION_TOP}px; text-align: center; opacity: 0; z-index: 90; }}
      .who {{ display: inline-block; color: #fff; font-weight: 900; font-size: 32px; letter-spacing: 0.08em; padding: 6px 20px;
              border-radius: 20px; border: 5px solid var(--ink); margin-bottom: 10px; }}
      .ctext {{ font-weight: 900; font-size: 74px; line-height: 1.1; color: #fff;
                text-shadow: -5px -5px 0 #222, 5px -5px 0 #222, -5px 5px 0 #222, 5px 5px 0 #222, 0 7px 0 #222, 0 9px 12px rgba(0,0,0,0.45); }}
      .w {{ color: #FFFFFF; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-width="{W}" data-height="{H}">
{body}
      <audio id="mix" class="clip" src="mix.wav" data-start="0" data-duration="{total:.3f}" data-track-index="1" data-volume="1"></audio>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {tl_js}
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
""", [(x.split("(")[0].replace("audio_", ""), float(x.split("(")[1].rstrip(");"))) for x in js if x.startswith("audio_")]


# ---------------------------------------------------------------- main
def check_timeline(ep, shots, total):
    """retention rules for single Reels (like ai-videos' check_timeline.py). Returns a list of warnings."""
    w = []
    single = bool(ep.get("slug"))
    first = shots[0]
    if single and not (first.get("hook") or first.get("title")):
        w.append("no hook text on the first frame")
    if single and total > 40:
        w.append(f"{total:.1f}s long: aim for 35 s or less")
    q = next((sh for sh in shots if sh.get("timer")), None)
    if single and q and q["start"] > 22:
        w.append(f"the question comes at {q['start']:.1f}s: viewers should see the puzzle by about 20 s")
    for i, sh in enumerate(shots):
        d = sh["end"] - sh["start"]
        moving = sh.get("overlay", {}).get("js") or sh.get("card") or sh.get("timer") or len(sh.get("lines", [])) > 1
        if d > 9 and not moving:
            w.append(f"shot {i} holds {d:.1f}s with little change: add a cut, zoom or prop animation")
        cy = sh.get("caption_y", CAPTION_TOP)
        if cy > 1320:
            w.append(f"shot {i}: captions at y {cy} run into the TikTok/Reels buttons")
    if single and shots[-1]["set"] != shots[0]["set"]:
        w.append("last shot is not the first shot's set: the Reel will not loop cleanly")
    return w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--lang", default="ur", choices=["ur", "en"])
    ap.add_argument("--no-subs", action="store_true", help="no English subtitles on the Urdu version")
    ap.add_argument("--check", action="store_true", help="only plan the timeline and print the retention checks")
    ap.add_argument("--no-word-times", action="store_true", help="estimate caption word timing instead of Whisper")
    a = ap.parse_args()
    ep = json.load(open(a.episode))
    global LANG, SUBS, WORD_TIMES
    LANG = a.lang
    WORD_TIMES = not a.no_word_times
    SUBS = LANG == "ur" and not a.no_subs
    TEXT.update(TEXTS[LANG])
    name = f"story_{int(ep['number']):03d}_part{int(ep['part'])}" + ("" if LANG == "ur" and int(ep["number"]) == 1 else f"_{LANG}")
    if ep.get("slug"):   # test formats: output/<slug>_<lang>.mp4
        name = f"{ep['slug']}_{LANG}"
    work = os.path.join(ROOT, "build", name)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(os.path.join(work, "vendor"))
    os.makedirs(os.path.join(work, "sets"))
    shutil.copy(os.path.join(ROOT, "node_modules/gsap/dist/gsap.min.js"), os.path.join(work, "vendor"))
    shutil.copy(os.path.join(ROOT, "branding", "avatar_teal.png"), os.path.join(work, "avatar.png"))
    used_cast = {c["id"] for sh in ep["shots"] for c in sh.get("cast", [])}
    for cid in used_cast:
        shutil.copytree(os.path.join(ROOT, "puppet", "cast", cid), os.path.join(work, "cast", cid))
    for sid in {sh["set"] for sh in ep["shots"]}:
        src = os.path.join(ROOT, "sets", sid, "background.png")
        if not os.path.exists(src):
            src = os.path.join(ROOT, "source", "background.png") if sid == "foxley_study" else src
        shutil.copy(src, os.path.join(work, "sets", f"{sid}.png"))

    print("1/4 voices ...")
    shots, track, events, total = plan(ep, LineCache(LANG))
    print(f"    {len(shots)} shots, {total:.1f}s")
    warns = check_timeline(ep, shots, total)
    for w in warns:
        print("    CHECK:", w)
    if a.check:
        return
    print("2/4 composition ...")
    html, extra = build_html(ep, shots, total)
    open(os.path.join(work, "index.html"), "w").write(html)
    print("3/4 music + mix ...")
    m = ep.get("music", {})
    music = audio.music_mystery(total + 0.5, bpm=m.get("bpm", 92), seed=int(ep["number"]))
    events = events + extra
    audio.mix(track, VSR, music, events, os.path.join(work, "mix.wav"), music_gain=m.get("gain", 0.5))
    if a.no_render:
        print("built", work)
        return
    print("4/4 rendering ...")
    out = os.path.join(ROOT, "output", name + ".mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    env = {**os.environ, "PUPPETEER_EXECUTABLE_PATH": "/opt/pw-browsers/chromium", "HYPERFRAMES_SKIP_SKILLS": "1"}
    subprocess.run(["npx", "hyperframes", "render", ".", "-o", out, "--fps", str(FPS), "--quiet",
                    "--quality", "draft" if a.draft else "looks"], cwd=work, env=env, check=True)
    print("done:", out)


if __name__ == "__main__":
    main()
