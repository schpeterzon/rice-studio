import math, random, subprocess, sys, os
OUT = sys.argv[1]

def ridge(w, h, base, amp, seed, n=6):
    r = random.Random(seed)
    comps = [(r.uniform(.6, 3.5) * (k + 1) / n * 6, r.uniform(0, 6.28), r.uniform(.3, 1)) for k in range(n)]
    pts = []
    for i in range(0, 241):
        x = w * i / 240; t = i / 240
        y = base - amp * sum(a * math.sin(f * t * math.pi + p) for f, p, a in comps) / len(comps) * 2.2
        pts.append(f"{x:.1f},{y:.1f}")
    return f"M0,{h} L" + " L".join(pts) + f" L{w},{h} Z"

def svg(w, h, body, defs=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs>{defs}</defs>{body}</svg>'

def day(w, h, lock=False):
    s = h / 2160; cx = w / 2 if lock else w * .66
    d = '''<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c3d7e4"/><stop offset=".55" stop-color="#eef0ea"/><stop offset=".7" stop-color="#f6ead6"/></linearGradient>
<linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#dfe7e8"/><stop offset="1" stop-color="#9fb7c4"/></linearGradient>
<radialGradient id="halo"><stop offset="0" stop-color="#fff8e8" stop-opacity=".95"/><stop offset=".25" stop-color="#fff3dc" stop-opacity=".55"/><stop offset="1" stop-color="#fff3dc" stop-opacity="0"/></radialGradient>
<linearGradient id="mist" x1="0" y1="0" x2="0" y2="1"><stop offset=".3" stop-color="#f4f1ea" stop-opacity="0"/><stop offset=".68" stop-color="#f4f1ea" stop-opacity=".85"/><stop offset="1" stop-color="#f4f1ea" stop-opacity=".2"/></linearGradient>'''
    b = f'<rect width="{w}" height="{h}" fill="url(#sky)"/><circle cx="{cx}" cy="{h*.40}" r="{h*.42}" fill="url(#halo)"/><circle cx="{cx}" cy="{h*.40}" r="{h*.055}" fill="#fffaf0"/>'
    cols = ["#c4d4de", "#a9bfcd", "#8aa5b7", "#6a889e", "#4b6a80"]
    layers = 3 if lock else 5
    for i in range(layers):
        j = i + (5 - layers)
        b += f'<path d="{ridge(w, h, h*(.52+.04*j), h*(.05+.025*j), 11+j)}" fill="{cols[j]}"/>'
    b += f'<rect y="{h*.72}" width="{w}" height="{h*.28}" fill="url(#sea)"/>'
    r = random.Random(3)
    for k in range(70):
        y = h * .73 + (h * .27) * (k / 70) ** 1.3; ww = r.uniform(.03, .22) * w * (1 - k / 90)
        x = cx + r.gauss(0, w * .05) - ww / 2
        b += f'<rect x="{x:.0f}" y="{y:.0f}" width="{ww:.0f}" height="{max(2,3*s):.0f}" rx="{2*s:.1f}" fill="#fffaf0" opacity="{r.uniform(.15,.5)*(1-k/80):.2f}"/>'
    if lock:
        b += f'<rect width="{w}" height="{h}" fill="url(#mist)"/>'
    return svg(w, h, b, d)

def night(w, h, lock=False):
    s = h / 2160; r = random.Random(7)
    mx, my = (w / 2, h * .3) if lock else (w * .24, h * .22)
    d = f'''<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0c1233"/><stop offset=".45" stop-color="#070a1c"/><stop offset=".7" stop-color="#000"/></linearGradient>
<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{60*s}"/></filter>
<filter id="glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="{25*s}"/></filter>
<mask id="cres"><circle cx="{mx}" cy="{my}" r="{h*.05}" fill="#fff"/><circle cx="{mx+h*.022}" cy="{my-h*.012}" r="{h*.046}" fill="#000"/></mask>'''
    if lock:
        b = f'<rect width="{w}" height="{h}" fill="#000"/>'
        for k in range(60):
            b += f'<circle cx="{r.uniform(0,w):.0f}" cy="{r.uniform(0,h*.55):.0f}" r="{r.uniform(1,2.4)*s:.1f}" fill="#cfd6ff" opacity="{r.uniform(.15,.6):.2f}"/>'
        b += f'<circle cx="{mx}" cy="{my}" r="{h*.05}" fill="#e8e0c8" mask="url(#cres)" opacity=".9"/><rect x="{w*.3}" y="{h*.72}" width="{w*.4}" height="{2*s:.1f}" fill="#2a3566"/>'
        return svg(w, h, b, d)
    b = f'<rect width="{w}" height="{h}" fill="url(#sky)"/>'
    for k in range(260):
        y = r.uniform(0, h * .62)
        b += f'<circle cx="{r.uniform(0,w):.0f}" cy="{y:.0f}" r="{r.uniform(.8,2.8)*s:.1f}" fill="#dfe4ff" opacity="{r.uniform(.1,.75)*(1-y/(h*.7)):.2f}"/>'
    b += f'<path d="{ridge(w,h,h*.42,h*.10,41)}" fill="#22c1a8" opacity=".16" filter="url(#blur)"/>'
    b += f'<path d="{ridge(w,h,h*.36,h*.12,43)}" fill="#7a5cff" opacity=".10" filter="url(#blur)"/>'
    b += f'<rect width="{w}" height="{h}" fill="url(#sky)" opacity=".35"/>'
    b += f'<circle cx="{mx}" cy="{my}" r="{h*.07}" fill="#e8e0c8" opacity=".12" filter="url(#glow)"/><circle cx="{mx}" cy="{my}" r="{h*.05}" fill="#efe7cf" mask="url(#cres)"/>'
    for i, c in enumerate(["#0d1226", "#070915", "#000000"]):
        b += f'<path d="{ridge(w,h,h*(.6+.05*i),h*(.07+.03*i),51+i)}" fill="{c}"/>'
    for k in range(30):
        y = h * .8 + k * h * .006; ww = r.uniform(.01, .05) * w
        b += f'<rect x="{mx-ww/2+r.gauss(0,w*.01):.0f}" y="{y:.0f}" width="{ww:.0f}" height="{2*s:.1f}" fill="#efe7cf" opacity="{.35*(1-k/30):.2f}"/>'
    return svg(w, h, b, d)

def moss(w, h, lock=False):
    s = h / 2160
    d = '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#28302b"/><stop offset="1" stop-color="#3a453e"/></linearGradient>'
    b = f'<rect width="{w}" height="{h}" fill="url(#bg)"/>'
    sx, sy, R = w * .70, h * .44, h * .2
    if not lock:
        b += f'<circle cx="{sx}" cy="{sy}" r="{R}" fill="#c9c1ae"/><circle cx="{sx-R*.25}" cy="{sy-R*.3}" r="{R*.55}" fill="#d6cfbd" opacity=".5"/>'
    N = 64
    for i in range(N):
        y0 = h * (-.1 + 1.2 * i / N); pts = []
        for k in range(0, 161):
            x = w * k / 160; t = k / 160
            y = y0 + h*.06*math.sin(t*5.2 + i*.11) + h*.035*math.sin(t*11.3 - i*.07) + h*.09*math.exp(-((t-.55)**2)/.04)*math.sin(i*.05)
            pts.append(f"{x:.0f},{y:.0f}")
        warm = abs(i - N * .52) < 3
        col = "#d8bd86" if warm else "#9fb5a3"; op = .65 if warm else (.10 + .25 * abs(math.sin(i * .37)))
        b += f'<path d="M{" L".join(pts)}" fill="none" stroke="{col}" stroke-width="{(3 if warm else 2)*s:.1f}" opacity="{op:.2f}"/>'
    if lock:
        b += f'<rect width="{w}" height="{h}" fill="#1e2420" opacity=".45"/>'
    return svg(w, h, b, d)

def slate(w, h, lock=False):
    s = h / 2160; u = h / 6; cx = w / 2
    b = f'<rect width="{w}" height="{h}" fill="#343c45"/><rect y="{h*.62}" width="{w}" height="{h*.38}" fill="#2b3239"/>'
    for k in range(6):
        b += f'<rect y="{h*.62 + k*u*.32}" width="{w}" height="{3*s:.1f}" fill="#4a5561" opacity="{.8-k*.1:.2f}"/>'
    x0 = cx - 3 * u
    if lock:
        b += f'<path d="M{cx-1.4*u},{h*.62} A{1.4*u},{1.4*u} 0 0 1 {cx+1.4*u},{h*.62} Z" fill="#c9b48c"/>'
        b += f'<circle cx="{cx}" cy="{h*.62 - 2.0*u}" r="{.22*u}" fill="#b86f58"/>'
        return svg(w, h, b)
    b += f'<path d="M{x0},{h*.62} L{x0},{h*.62-2.2*u} A{2.2*u},{2.2*u} 0 0 1 {x0+2.2*u},{h*.62} Z" fill="#56677a"/>'
    b += f'<path d="M{cx-1.2*u},{h*.62} A{1.6*u},{1.6*u} 0 0 1 {cx+2.0*u},{h*.62} Z" fill="#c9b48c"/>'
    b += f'<circle cx="{cx+.4*u}" cy="{h*.62-2.35*u}" r="{.32*u}" fill="#b86f58"/>'
    b += f'<rect x="{cx+2.3*u}" y="{h*.62-3.1*u}" width="{.5*u}" height="{3.1*u}" fill="#8a9aa8"/>'
    b += f'<rect x="{cx+2.9*u}" y="{h*.62-1.5*u}" width="{.5*u}" height="{1.5*u}" fill="#6e7f8f"/>'
    for k in range(5):
        b += f'<circle cx="{x0+.35*u + k*.38*u}" cy="{h*.62-3.2*u}" r="{.07*u}" fill="#c9b48c" opacity=".8"/>'
    b += f'<path d="M{cx+2.3*u},{h*.62+.6*u} A{1.2*u},{1.2*u} 0 0 0 {cx+4.7*u},{h*.62+.6*u}" fill="none" stroke="#c9b48c" stroke-width="{10*s:.0f}" opacity=".5"/>'
    return svg(w, h, b)

for name, fn in [("day", day), ("night", night), ("neutral-moss", moss), ("neutral-slate", slate)]:
    os.makedirs(f"{OUT}/{name}", exist_ok=True)
    for tag, (w, h, lk) in {"desktop-4k": (3840, 2160, False), "desktop-ultrawide": (3440, 1440, False), "lockscreen": (3840, 2160, True)}.items():
        p = f"{OUT}/{name}/{tag}"
        open(p + ".svg", "w").write(fn(w, h, lk))
        subprocess.run(["magick", p + ".svg", p + ".png"], check=True)
        os.remove(p + ".svg")
        print(p)
