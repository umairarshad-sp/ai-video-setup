"""Teen Bulb v2, "Tehkhane Ke Bulb" (2026-11-28): the owner's two ChatGPT sets, painted props animated in place.

    python3 studio/write_bulb_v2.py   -> episodes/riddle_bulb2.json

Ground floor (ghar_switchboard): three painted switches, a painted clock, the basement door.
Basement (tehkhana_bulbs): three painted bulbs, named A, B, C. Switch 1 -> C, switch 2 -> A, switch 3 -> B,
so the answer is a real mapping, not just "1, 2, 3".
Overlays use "world": true, so they stay on the painted props while the camera moves.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INK = "#2B2B2B"
KX, KY = 1080 / 941, 1920 / 1672          # set image px -> frame px

# painted props, measured on the set images (image px)
SW = [(61, 542, 99, 631), (107, 547, 143, 632), (150, 551, 185, 634)]
BOARD = (21, 509, 201, 665)
CLOCK = (721.7, 430, 96)                   # centre x, y, face radius
BULBS = [(216, 337), (477, 337), (756, 337)]
NAMES = ["A", "B", "C"]
MAP = {1: "C", 2: "A", 3: "B"}             # switch -> bulb


def fx(x): return x * KX
def fy(y): return y * KY


def ln(who, cap, say, en, **k):
    return {"who": who, "caption": cap, "say": say, "en": en, **k}


def pop(idx, t):
    return f'tl.fromTo("#{{sid}}-{idx}", {{opacity: 0, scale: 0.3}}, {{opacity: 1, scale: 1, duration: 0.3, ease: "back.out(3)"}}, {t});'


def tag(text, x, y, idx, bg="#C8342B", fs=30, hidden=True):
    return (f'<div id="{{sid}}-{idx}" style="position:absolute;left:{x:.0f}px;top:{y:.0f}px;transform:translateX(-50%);background:{bg};color:#fff;'
            f'font-weight:900;font-size:{fs}px;white-space:nowrap;padding:2px 12px;border:4px solid {INK};border-radius:12px;{"opacity:0;" if hidden else ""}">{text}</div>')


def switches(on=(), timeline=(), marks=False, labels_at=None, clock_at=None):
    """on: switches already on at shot start; timeline: [(n, 'on'|'off', t)]"""
    html, js, sfx = "", [], []
    for i, (x0, y0, x1, y1) in enumerate(SW):
        n = i + 1
        X0, Y0, X1, Y1 = fx(x0), fy(y0), fx(x1), fy(y1)
        lit = n in on
        html += (f'<div id="{{sid}}-on{n}" style="position:absolute;left:{X0 + 3:.0f}px;top:{Y0 + 3:.0f}px;width:{X1 - X0 - 6:.0f}px;height:{(Y1 - Y0) / 2:.0f}px;'
                 f'background:rgba(46,158,79,0.85);border-radius:6px;opacity:{1 if lit else 0}"></div>')
        if marks:
            html += tag("?", (X0 + X1) / 2, Y1 + 10, f"q{n}", bg="#1F4E5F", fs=34, hidden=False)
        if labels_at:
            html += tag(MAP[n], (X0 + X1) / 2, Y1 + 10, f"lab{n}", bg=["#E8762B", "#2E9E4F", "#1F4E5F"][i], fs=38)
            js.append(pop(f"lab{n}", labels_at[i]))
            sfx.append(["stamp", labels_at[i]])
    for n, state, t in timeline:
        js.append(f'tl.to("#{{sid}}-on{n}", {{opacity: {1 if state == "on" else 0}, duration: 0.08}}, {t});')
        sfx.append(["pop", t])
        js.append(f'tl.fromTo("#{{sid}}-on{n}", {{scaleY: 1.3}}, {{scaleY: 1, duration: 0.2}}, {t});')
    if clock_at:
        cx, cy, r = fx(CLOCK[0]), fy(CLOCK[1]), CLOCK[2] * KX
        html += (f'<svg style="position:absolute;left:{cx - r:.0f}px;top:{cy - r:.0f}px;width:{2 * r:.0f}px;height:{2 * r:.0f}px;overflow:visible" viewBox="-100 -100 200 200">'
                 f'<line x1="0" y1="0" x2="0" y2="-45" stroke="{INK}" stroke-width="9" stroke-linecap="round" transform="rotate(90)"/>'
                 f'<g id="{{sid}}-mh"><line x1="0" y1="0" x2="0" y2="-72" stroke="#C8342B" stroke-width="7" stroke-linecap="round"/></g>'
                 f'<circle r="8" fill="{INK}"/></svg>')
        js.append(f'tl.fromTo("#{{sid}}-mh", {{rotation: 0, svgOrigin: "0 0"}}, {{rotation: 360, svgOrigin: "0 0", duration: 1.4, ease: "power1.inOut"}}, {clock_at});')
        html += tag("5 MINUTE BAAD...", cx - 90, cy + r + 18, "five", bg="#1F4E5F", fs=34)
        js += [pop("five", f"{clock_at}+0.2")]
        sfx += [["tick", clock_at], ["tick", f"{clock_at}+0.5"], ["tick", f"{clock_at}+1.0"]]
    return {"html": html, "js": js, "sfx": sfx, "world": True}


def bulbs(lit_at=None, warm_at=None, cold_at=None, names=True):
    html, js, sfx = "", [], []
    for i, (bx, by) in enumerate(BULBS):
        X, Y = fx(bx), fy(by)
        html += (f'<div id="{{sid}}-glow{i}" style="position:absolute;left:{X - 150:.0f}px;top:{Y - 150:.0f}px;width:300px;height:300px;border-radius:50%;'
                 f'background:radial-gradient(closest-side, rgba(255,236,150,1), rgba(255,214,90,0.55) 35%, rgba(255,200,80,0) 100%);opacity:0;mix-blend-mode:normal"></div>'
                 f'<div id="{{sid}}-core{i}" style="position:absolute;left:{X - 30:.0f}px;top:{Y - 36:.0f}px;width:60px;height:72px;border-radius:50%;'
                 f'background:radial-gradient(closest-side, #FFFDE8, #FFE680 70%, rgba(255,230,128,0));opacity:0"></div>')
        if names:
            html += tag(NAMES[i], X, Y + 52, f"n{i}", bg="#2B2B2B", fs=36, hidden=False)
    if lit_at:   # bulb A is on (switch 2)
        js += [f'tl.to("#{{sid}}-glow0", {{opacity: 1, duration: 0.25}}, {lit_at});', f'tl.to("#{{sid}}-core0", {{opacity: 1, duration: 0.15}}, {lit_at});',
               f'tl.to("#{{sid}}-glow0", {{opacity: 0.8, duration: 0.6, yoyo: true, repeat: 7, ease: "sine.inOut"}}, {lit_at}+0.3);']
        html += tag("JAL RAHA!", fx(BULBS[0][0]), fy(BULBS[0][1]) + 110, "jal", bg="#E8762B")
        js.append(pop("jal", f"{lit_at}+0.3"))
        sfx.append(["reveal", lit_at])
    if warm_at:  # bulb C is warm (switch 1)
        X, Y = fx(BULBS[2][0]), fy(BULBS[2][1])
        html += (f'<div id="{{sid}}-heat" style="position:absolute;left:{X - 55:.0f}px;top:{Y - 140:.0f}px;width:110px;height:80px;opacity:0">'
                 f'<svg viewBox="0 0 110 80" width="100%" height="100%"><path d="M22 76 q-12 -16 0 -32 q12 -16 0 -34 M55 76 q-12 -16 0 -32 q12 -16 0 -34 '
                 f'M88 76 q-12 -16 0 -32 q12 -16 0 -34" fill="none" stroke="#FF5A36" stroke-width="7" stroke-linecap="round"/></svg></div>')
        html += tag("GARAM!", X, Y + 110, "garam", bg="#C8342B")
        js += [f'tl.fromTo("#{{sid}}-heat", {{opacity: 0, y: 14}}, {{opacity: 1, y: 0, duration: 0.4}}, {warm_at});',
               f'tl.to("#{{sid}}-heat", {{y: -10, duration: 0.5, yoyo: true, repeat: 7, ease: "sine.inOut"}}, {warm_at}+0.4);',
               pop("garam", f"{warm_at}+0.3")]
        sfx.append(["boing", warm_at])
    if cold_at:  # bulb B is cold (switch 3)
        html += tag("THANDA", fx(BULBS[1][0]), fy(BULBS[1][1]) + 110, "thanda", bg="#1F4E5F")
        js.append(pop("thanda", cold_at))
        sfx.append(["pop", cold_at])
    return {"html": html, "js": js, "sfx": sfx, "world": True}


STILL = {"from": {"focus": [0.5, 0.62], "zoom": 1.0}, "to": {"focus": [0.5, 0.62], "zoom": 1.0}}
BOARD_CAM = {"from": {"focus": [0.2, 0.36], "zoom": 1.6}, "to": {"focus": [0.2, 0.36], "zoom": 1.7}}
WIDE_CAM = {"from": {"focus": [0.45, 0.33], "zoom": 1.12}, "to": {"focus": [0.45, 0.33], "zoom": 1.16}}
DUO = [{"id": "raju", "x": 0.34}, {"id": "kareem", "x": 0.72, "face": "left"}]
G, T = "ghar_switchboard", "tehkhana_bulbs"

s0 = {"set": G, "cast": DUO, "camera": STILL, "sfx": [["sting", 0.0]], "caption_y": 1290, "hold": 0.1,
      "hook": {"text": "EK HI MAUKA! NEECHE SIRF EK BAAR!", "y": 160, "dur": 99}, "overlay": switches(marks=True),
      "lines": [ln("kareem", "Yeh teen switch, neeche tehkhane ke teen bulb jalaate hain.", "ये तीन स्विच, नीचे तहख़ाने के तीन बल्ब जलाते हैं।",
                   "These three switches light three bulbs down in the basement."),
                ln("kareem", "Batao kaunsa switch kaunsa bulb! Lekin neeche sirf ek baar ja sakte ho!",
                   "बताओ कौनसा स्विच कौनसा बल्ब! लेकिन नीचे सिर्फ़ एक बार जा सकते हो!",
                   "Tell me which switch is which bulb! But you can only go down once!", after="signature_scheming")]}
ep = {"number": 318, "part": 1, "slug": "riddle_bulb2", "title": {"ur": "TEHKHANE KE BULB", "en": "THE BASEMENT BULBS"},
      "handle": "@AskFoxley", "music": {"bpm": 100, "gain": 0.5},
      "answer_note": "Switch 1 on for 5 minutes, off; switch 2 on; go down: lit = switch 2 (A), warm = switch 1 (C), cold = switch 3 (B).",
      "shots": [
    s0,
    {"set": T, "transition": "whoosh", "cast": [], "dark": 0.25, "caption_y": 1290, "hold": 0.2,
     "camera": {"from": {"focus": [0.5, 0.3], "zoom": 1.15}, "to": {"focus": [0.5, 0.3], "zoom": 1.25}}, "overlay": bulbs(),
     "lines": [ln("foxley", "Tehkhane mein teen bulb: A, B aur C. Upar se dikhte hi nahi!", "तहख़ाने में तीन बल्ब: ए, बी और सी। ऊपर से दिखते ही नहीं!",
                  "Three bulbs in the basement: A, B and C. You can't see them from upstairs!")]},
    {"set": G, "transition": "whoosh", "cast": [], "camera": BOARD_CAM, "timer": 3, "timer_y": 1500, "caption_y": 1290,
     "sfx": [["riser", 0.0]], "hold": 0.6, "overlay": switches(marks=True),
     "cta": {"after_timer": True, "y": 160, "main": "KAISE LABEL KAROGE? COMMENT KARO!", "sub": "Jawab abhi aa raha hai..."},
     "lines": [ln("foxley", "Kaise pata karoge? Teen second!", "कैसे पता करोगे? तीन सेकंड!", "How do you find out? Three seconds!")]},
    {"set": G, "transition": "whoosh", "cast": [], "camera": WIDE_CAM, "caption_y": 1290, "hold": 0.3,
     "overlay": switches(timeline=[(1, "on", "@L0+0.4"), (1, "off", "@L0+2.9"), (2, "on", "@L1+0.4")], clock_at="@L0+1.2"),
     "lines": [ln("foxley", "Switch ek on karo, paanch minute ruko, phir off kar do.", "स्विच एक ऑन करो, पाँच मिनट रुको, फिर ऑफ़ कर दो।",
                  "Turn switch one on, wait five minutes, then turn it off.", sfx_before="reveal"),
               ln("foxley", "Ab switch do on karo, aur seedha neeche jao!", "अब स्विच दो ऑन करो, और सीधा नीचे जाओ!",
                  "Now turn switch two on, and go straight down!")]},
    {"set": T, "transition": "whoosh", "cast": [{"id": "raju", "x": 0.55}], "dark": 0.3, "caption_y": 1290, "hold": 0.4,
     "camera": {"from": {"focus": [0.5, 0.45], "zoom": 1.05}, "to": {"focus": [0.5, 0.45], "zoom": 1.1}},
     "overlay": bulbs(lit_at="@L0+0.2", warm_at="@L1+0.1", cold_at="@L2+0.3"),
     "lines": [ln("foxley", "Jo bulb jal raha hai, woh switch do ka.", "जो बल्ब जल रहा है, वो स्विच दो का।", "The bulb that's on is switch two."),
               ln("raju", "Sss! Yeh bujha hai, par garam hai!", "स्स्स! ये बुझा है, पर गरम है!", "Ouch! This one's off, but it's hot!", pose="shocked"),
               ln("foxley", "Aur jo thanda hai, woh teen!", "और जो ठंडा है, वो तीन!", "And the cold one is three!")]},
    {"set": G, "transition": "whoosh", "cast": [], "camera": BOARD_CAM, "caption_y": 1290, "hold": 0.5,
     "overlay": switches(labels_at=["@L0+0.2", "@L0+0.6", "@L0+1.0"]),
     "stamp": {"text": "KAMAAL!", "on": None, "line": 0, "y": 1560},
     "lines": [ln("kareem", "Waah! Ek hi chakkar mein sab sahi!", "वाह! एक ही चक्कर में सब सही!", "Wow! All correct in a single trip!", pose="shocked")]},
    {**{k: v for k, v in s0.items() if k not in ("hook", "lines", "sfx", "caption_y", "hold")}, "hold": 0.6,
     "overlay": switches(marks=True)},
]}

json.dump(ep, open(os.path.join(ROOT, "episodes", "riddle_bulb2.json"), "w"), indent=2, ensure_ascii=False)
print("wrote episodes/riddle_bulb2.json")
