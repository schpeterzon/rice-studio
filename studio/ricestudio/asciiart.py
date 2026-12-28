"""ASCII art for Rice Studio.

Two jobs:
  * convert pictures, GIFs and videos into ASCII animations that the live wallpaper engine plays
    (frames are stored as RGB per character cell; the engine picks the characters, so it can still
    react to the pointer and to sound)
  * build terminal logos (built-in shapes, text, pictures, the distro logo) with colours and
    animation effects, rendered as ANSI text for fastfetch

Pillow is used for text and pictures, ffmpeg for videos/GIFs (Pillow handles GIFs too).
"""
import base64, json, math, os, random, re, shutil, subprocess, time, zlib
from pathlib import Path

CELL_ASPECT = 2.0          # a terminal/monospace cell is about twice as tall as it is wide
RAMP = " .:-=+*#%@"
MOST = 1600                # characters across: more than this can't be told apart on a screen
ROOM = 3e6, 96e6           # bytes of colours to keep at most, for a still picture and for a moving one

def _pil():
    try:
        from PIL import Image  # noqa: F401
        return True
    except ImportError:
        return False

def _need_pil():
    if not _pil():
        raise RuntimeError("Pillow is needed for this (python3-pillow / python-pillow)")


# ============================================================ picture / video -> wallpaper animation
def probe(path):
    """(width, height, is_animated) of an image or video."""
    path = str(path)
    if shutil.which("ffprobe"):
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                            "-show_entries", "stream=width,height,nb_read_packets", "-of", "json", path],
                           capture_output=True, text=True, timeout=60)
        try:
            s = json.loads(r.stdout)["streams"][0]
            return int(s["width"]), int(s["height"]), int(s.get("nb_read_packets") or 1) > 1
        except (KeyError, IndexError, ValueError):
            pass
    _need_pil()
    from PIL import Image
    with Image.open(path) as im:
        return im.width, im.height, getattr(im, "n_frames", 1) > 1

def _length(path):
    """Seconds, or None when ffprobe can't tell."""
    if not shutil.which("ffprobe"):
        return None
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, timeout=60)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None

def detail(src, fps=1, seconds=1):
    """How many characters across convert() keeps of a file."""
    w, h, animated = probe(src)
    return _detail(w, h, math.ceil(fps * min(seconds, _length(src) or seconds)) if animated else 1)

def _detail(w, h, frames):
    """How many characters across to keep of a w×h file: as many as fit, so the size can be chosen later."""
    room = math.sqrt(ROOM[frames > 1] * CELL_ASPECT * w / (3 * h * frames))
    return min(w, MOST, max(200, int(room)))

def _frames_ffmpeg(src, cols, rows, fps, seconds, contrast, saturation, animated=True):
    vf = (f"fps={fps}," if animated else "") + f"scale={cols}:{rows}:flags=area,eq=contrast={contrast}:saturation={saturation}"
    cmd = ["ffmpeg", "-v", "error", "-i", str(src), "-frames:v", str(max(1, int(fps * seconds))),
           "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg: " + r.stderr.decode(errors="replace").strip()[-300:])
    size = cols * rows * 3
    n = len(r.stdout) // size
    if n == 0:
        raise RuntimeError("ffmpeg produced no frames")
    return r.stdout[: n * size], n

def _frames_pil(src, cols, rows, fps, seconds, contrast, saturation):
    _need_pil()
    from PIL import Image, ImageEnhance, ImageSequence
    out, n = bytearray(), 0
    with Image.open(src) as im:
        for fr in ImageSequence.Iterator(im):
            f = fr.convert("RGB").resize((cols, rows), Image.LANCZOS)
            if contrast != 1:
                f = ImageEnhance.Contrast(f).enhance(contrast)
            if saturation != 1:
                f = ImageEnhance.Color(f).enhance(saturation)
            out += f.tobytes()
            n += 1
            if n >= fps * seconds:
                break
    return bytes(out), n

def convert(src, dest_dir, name=None, cols=None, fps=12, seconds=10, contrast=1.15, saturation=1.2, view=None, log=print):
    """Convert an image/GIF/video into  dest_dir/anim.js  (+ info.json, thumb.png).

    cols: how many characters across to keep. None keeps as much detail as makes sense, and how large the
    characters are is up to whoever shows it. view: how many to show across where no size is chosen.

    anim.js registers  window.RICE_ASCII[<id>] = {cols, rows, fps, frames, view, data}  where data is
    base64(zlib(RGB bytes of every frame)). Loaded as a <script>, which works from file:// pages."""
    src = Path(src).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(src)
    w, h, animated = probe(src)
    fps = max(1, min(60, int(fps))) if animated else 1
    if cols:
        cols = int(max(20, min(600, cols)))
        view = view or cols
    else:
        cols = max(20, detail(src, fps, seconds))
    rows = max(8, round(cols * h / w / CELL_ASPECT))
    log(f"Converting {src.name}: {w}×{h} → {cols}×{rows} characters" + (f", {fps} fps" if animated else ""))
    if shutil.which("ffmpeg"):
        data, n = _frames_ffmpeg(src, cols, rows, fps, seconds if animated else 1, contrast, saturation, animated)
    else:
        data, n = _frames_pil(src, cols, rows, fps, seconds, contrast, saturation)
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    key = re.sub(r"[^a-z0-9]+", "-", (name or src.stem).lower()).strip("-") or "media"
    payload = {"cols": cols, "rows": rows, "fps": fps, "frames": n, "view": view or 320, "name": name or src.stem,
               "data": base64.b64encode(zlib.compress(data, 9 if len(data) < 4e6 else 6)).decode()}
    part = dest / "anim.js.part"      # a wallpaper may be reading the file that is there
    part.write_text("(window.RICE_ASCII = window.RICE_ASCII || {})[" + json.dumps(key) + "] = "
                    + json.dumps(payload, separators=(",", ":")) + ";\n")
    part.replace(dest / "anim.js")
    info = {k: v for k, v in payload.items() if k != "data"}
    info.update(source=str(src), created=time.strftime("%Y-%m-%dT%H:%M:%S"), seconds=round(n / fps, 1))
    (dest / "info.json").write_text(json.dumps(info, indent=2))
    _thumb(data[: cols * rows * 3], cols, rows, dest / "thumb.png")
    log(f"Saved {n} frame(s) to {dest}")
    return info

def _thumb(frame, cols, rows, path):
    """A small preview of the first frame drawn the way the wallpaper draws it (dots on black)."""
    if not _pil():
        return
    from PIL import Image, ImageDraw
    if cols > 200:
        im = Image.frombytes("RGB", (cols, rows), frame)
        cols, rows = 200, max(8, round(200 * rows / cols))
        frame = im.resize((cols, rows), Image.BOX).tobytes()
    cw, ch = 4, 8
    im = Image.new("RGB", (cols * cw, rows * ch), (0, 0, 0))
    d = ImageDraw.Draw(im)
    for y in range(rows):
        for x in range(cols):
            j = (y * cols + x) * 3
            r, g, b = frame[j], frame[j + 1], frame[j + 2]
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
            if lum < 0.07:
                continue
            rad = 0.6 + lum * 1.6
            cx, cy = x * cw + cw / 2, y * ch + ch / 2
            d.ellipse((cx - rad, cy - rad * 1.6, cx + rad, cy + rad * 1.6), fill=(min(255, int(r * 1.3)), min(255, int(g * 1.3)), min(255, int(b * 1.3))))
    im.thumbnail((480, 270))
    im.save(path)

def load_anim(js_path):
    """Read anim.js back: (info, list of frames as bytes)."""
    txt = Path(js_path).read_text()
    payload = json.loads(txt[txt.index("] = ") + 4: txt.rstrip().rindex(";")])
    data = zlib.decompress(base64.b64decode(payload["data"]))
    size = payload["cols"] * payload["rows"] * 3
    return payload, [data[i * size:(i + 1) * size] for i in range(payload["frames"])]

def play_in_terminal(js_path, seconds=None, width=None):
    """Play a converted animation in the terminal (truecolor), scaled to fit."""
    info, frames = load_anim(js_path)
    tw, th = shutil.get_terminal_size((100, 30))
    cols, rows = info["cols"], info["rows"]
    s = max(cols / (width or tw), rows / (th - 1), 1)
    oc, orows = int(cols / s), int(rows / s)
    end = time.time() + (seconds or max(3, len(frames) / info["fps"]))
    out = os.sys.stdout
    out.write("\x1b[?25l\x1b[2J")
    try:
        i = 0
        while time.time() < end:
            fr = frames[i % len(frames)]
            buf = ["\x1b[H"]
            for y in range(orows):
                for x in range(oc):
                    j = (int(y * s) * cols + int(x * s)) * 3
                    r, g, b = fr[j], fr[j + 1], fr[j + 2]
                    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
                    c = RAMP[min(len(RAMP) - 1, int(lum * len(RAMP)))] if lum >= 0.07 else " "
                    buf.append(f"\x1b[38;2;{min(255, int(r * 1.25))};{min(255, int(g * 1.25))};{min(255, int(b * 1.25))}m{c}")
                buf.append("\x1b[0m\n")
            out.write("".join(buf))
            out.flush()
            i += 1
            time.sleep(1 / info["fps"])
    finally:
        out.write("\x1b[0m\x1b[?25h\n")


# ============================================================ logos
# A logo is a grid of cells: [char, fg (r,g,b)|None, bg (r,g,b)|None]
STYLES = {"blocks": "Blocks ▀▄█", "braille": "Braille ⣿ (fine detail)", "ascii": "ASCII characters"}

def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def _shape_fn(name):
    """Built-in logo shapes: (aspect w/h, f(u, v) -> coverage 0..1), u,v in [-1, 1]."""
    def orbit(u, v):
        x, y = u * 1.6, v
        planet = x * x + y * y < 0.4
        a = math.radians(-18)
        rx, ry = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        e = (rx / 1.5) ** 2 + (ry / 0.36) ** 2 - 1
        front = ry > 0                              # the lower half of the ring passes in front
        if abs(e) < 0.24 and (front or not planet):
            return 1
        if planet and front and abs(e) < 0.6:       # a gap so the ring reads in front of the planet
            return 0
        return 1 if planet else 0
    def eye(u, v):
        x, y = u, v * 0.62
        lid = 0.6 * max(0, 1 - x * x) ** 0.8
        if abs(y) > lid:
            return 0
        d = math.hypot(x, y / 0.62 * 0.62)
        if d < 0.15:
            return 0
        if d < 0.38:
            return 1
        return 1 if abs(y) > lid - 0.12 else 0
    def ring(u, v):
        r = math.hypot(u, v)
        return 1 if 0.55 < r < 0.95 and not (abs(u) < 0.12 and v < 0) else 0
    def sun(u, v):
        r, a = math.hypot(u, v), math.atan2(v, u)
        if r < 0.42:
            return 1
        return 1 if 0.58 < r < 0.98 and abs(((a / (2 * math.pi) * 12) % 1) - 0.5) < 0.17 else 0
    def diamond(u, v):
        m = abs(u) + abs(v)
        return 1 if m < 0.22 or 0.55 < m < 0.98 else 0
    def wave(u, v):
        for k in (-0.5, 0, 0.5):
            if abs(v - k - 0.22 * math.sin(u * 3.2 + k * 4)) < 0.1:
                return 1
        return 0
    def mountain(u, v):
        x, y = u * 1.8, -v
        if math.hypot(x - 0.95, y - 0.55) < 0.26:
            return 1
        peak = max(0.9 - abs(x + 0.35) * 1.15, 0.55 - abs(x - 0.75) * 1.1)
        return 1 if -0.95 < y < peak and not (peak - 0.22 < y < peak - 0.12) else 0
    def bowl(u, v):
        x, y = u * 1.5, -v
        for k in (0.0, 0.17):                       # chopsticks
            if 0.25 < x < 1.45 and abs((y - 0.38 - k) - (x - 0.25) * 0.5) < 0.05:
                return 1
        if -1.0 <= y < -0.86 and abs(x) < 0.42:     # foot
            return 1
        if -0.86 <= y <= 0.06 and (x / 1.3) ** 2 + ((y - 0.06) / 0.92) ** 2 < 1:
            return 0 if -0.5 < y < -0.4 else 1      # bowl with a band
        if 0.13 <= y and (x / 1.08) ** 2 + ((y - 0.13) / 0.5) ** 2 < 1:
            return 1                                # rice
        return 0
    shapes = {"orbit": (1.6, orbit), "eye": (2.0, eye), "ring": (1.0, ring), "sun": (1.0, sun), "diamond": (1.0, diamond),
              "wave": (2.4, wave), "mountain": (1.8, mountain), "bowl": (1.5, bowl)}
    return shapes[name]

SHAPES = ["orbit", "eye", "ring", "sun", "diamond", "wave", "mountain", "bowl"]

class Pixels:
    """Square-pixel RGBA buffer, 2×4 pixels per character cell."""
    def __init__(self, pw, ph, data):
        self.pw, self.ph, self.data = pw, ph, data   # data: list of (r, g, b, a) with a in 0..1

    def at(self, x, y):
        return self.data[y * self.pw + x]

def _cells_for(aspect, rows):
    return max(1, round(aspect * rows * CELL_ASPECT)), rows

def pixels_from_shape(name, rows):
    aspect, fn = _shape_fn(name)
    cols, rows = _cells_for(aspect, rows)
    pw, ph = cols * 2, rows * 4
    data = []
    for y in range(ph):
        for x in range(pw):
            u = (x + 0.5) / pw * 2 - 1
            v = (y + 0.5) / ph * 2 - 1
            data.append((255, 255, 255, float(fn(u, v))))
    return Pixels(pw, ph, data)

def _pixels_from_pil(im, rows, width=None):
    from PIL import Image
    im = im.convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    if width:
        cols = width
        rows = max(1, round(cols * im.height / im.width / CELL_ASPECT))
    else:
        cols, rows = _cells_for(im.width / im.height, rows)
    im = im.resize((cols * 2, rows * 4), Image.LANCZOS)
    return Pixels(cols * 2, rows * 4, [(r, g, b, a / 255) for r, g, b, a in im.getdata()])

def find_font(pattern="sans:bold"):
    if os.path.isfile(pattern):
        return pattern
    if shutil.which("fc-match"):
        r = subprocess.run(["fc-match", "-f", "%{file}", pattern], capture_output=True, text=True)
        if r.stdout.strip() and os.path.isfile(r.stdout.strip()):
            return r.stdout.strip()
    for p in ("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.isfile(p):
            return p
    return None

def pixels_from_text(text, rows, font="sans:bold"):
    _need_pil()
    from PIL import Image, ImageDraw, ImageFont
    path = find_font(font)
    f = ImageFont.truetype(path, 160) if path else ImageFont.load_default()
    lines = (text or " ").split("\\n") if "\\n" in text else (text or " ").splitlines() or [" "]
    tmp = Image.new("L", (10, 10))
    d = ImageDraw.Draw(tmp)
    sizes = [d.textbbox((0, 0), ln or " ", font=f) for ln in lines]
    lh = max(b[3] - b[1] for b in sizes) + 20
    W = max(b[2] - b[0] for b in sizes) + 40
    im = Image.new("RGBA", (W, lh * len(lines) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, (ln, b) in enumerate(zip(lines, sizes)):
        d.text((20 - b[0], 10 + i * lh - b[1]), ln, font=f, fill=(255, 255, 255, 255))
    return _pixels_from_pil(im, rows)

def pixels_from_image(path, rows, frame=None):
    _need_pil()
    from PIL import Image
    with Image.open(path) as im:
        if frame is not None:
            im.seek(frame)
        return _pixels_from_pil(im.copy(), rows)

def image_frame_count(path):
    if not _pil():
        return 1
    from PIL import Image
    with Image.open(path) as im:
        return getattr(im, "n_frames", 1)

def grid_from_pixels(px, style="blocks"):
    cols, rows = px.pw // 2, px.ph // 4
    grid = []
    for cy in range(rows):
        row = []
        for cx in range(cols):
            p = [px.at(cx * 2 + dx, cy * 4 + dy) for dy in range(4) for dx in range(2)]   # row-major 2×4
            def avg(ps):
                a = sum(q[3] for q in ps)
                if a <= 0:
                    return None, 0
                return tuple(int(sum(q[i] * q[3] for q in ps) / a) for i in range(3)), a / len(ps)
            if style == "braille":
                bits = 0
                order = [(0, 0, 0x01), (0, 1, 0x02), (0, 2, 0x04), (1, 0, 0x08), (1, 1, 0x10), (1, 2, 0x20), (0, 3, 0x40), (1, 3, 0x80)]
                for dx, dy, bit in order:
                    if p[dy * 2 + dx][3] > 0.5:
                        bits |= bit
                col, _ = avg(p)
                row.append([chr(0x2800 + bits) if bits else " ", col, None])
            elif style == "ascii":
                col, cov = avg(p)
                lum = cov
                if col and any(q[3] > 0.5 for q in p):
                    lum = cov * (0.35 + 0.65 * (0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2]) / 255)
                ch = RAMP[min(len(RAMP) - 1, int(lum * len(RAMP)))] if cov > 0.12 else " "
                row.append([ch, col, None])
            else:  # blocks: top / bottom half
                top, tc = avg(p[:4])
                bot, bc = avg(p[4:])
                t_on, b_on = tc > 0.5, bc > 0.5
                if t_on and b_on:
                    if top == bot or _close(top, bot):
                        row.append(["█", top, None])
                    else:
                        row.append(["▀", top, bot])
                elif t_on:
                    row.append(["▀", top, None])
                elif b_on:
                    row.append(["▄", bot, None])
                else:
                    row.append([" ", None, None])
        grid.append(row)
    return _trim(grid)

def _close(a, b):
    return sum(abs(a[i] - b[i]) for i in range(3)) < 24

def _trim(grid):
    """Remove empty rows/columns around the logo."""
    def empty(c):
        return c[0] == " " and c[2] is None
    while grid and all(empty(c) for c in grid[0]):
        grid.pop(0)
    while grid and all(empty(c) for c in grid[-1]):
        grid.pop()
    if not grid:
        return [[[" ", None, None]]]
    left = min((next((i for i, c in enumerate(r) if not empty(c)), len(r)) for r in grid), default=0)
    right = max((len(r) - next((i for i, c in enumerate(reversed(r)) if not empty(c)), len(r)) for r in grid), default=0)
    return [r[left:right] for r in grid]

def colorize(grid, colors, mode="horizontal"):
    """Paint a gradient over the logo. mode: horizontal | vertical | diagonal | original"""
    if mode == "original" or not colors:
        return grid
    cs = [hex_rgb(c) if isinstance(c, str) else c for c in colors]
    H, W = len(grid), max(len(r) for r in grid)
    def at(t):
        if len(cs) == 1:
            return cs[0]
        t = max(0.0, min(1.0, t)) * (len(cs) - 1)
        k = min(len(cs) - 2, int(t))
        return mix(cs[k], cs[k + 1], t - k)
    out = []
    for y, row in enumerate(grid):
        nr = []
        for x, (ch, fg, bg) in enumerate(row):
            t = {"vertical": y / max(1, H - 1), "diagonal": (x / max(1, W - 1) + y / max(1, H - 1)) / 2}.get(mode, x / max(1, W - 1))
            c = at(t)
            nr.append([ch, c if ch != " " else None, None])   # gradient logos drop two-tone halves
        out.append(nr)
    return out

ANSI_BASIC = {30: (40, 42, 54), 31: (237, 94, 104), 32: (126, 201, 112), 33: (233, 196, 106), 34: (102, 153, 238),
              35: (198, 120, 221), 36: (86, 182, 194), 37: (220, 223, 228)}

def parse_ansi(text, basic=None):
    """ANSI coloured text -> grid (used for fastfetch's own distro logos). basic: a palette's 16 colours by
    their codes, 30 to 37 and 90 to 97."""
    basic = basic or {**ANSI_BASIC, **{c + 60: mix(v, (255, 255, 255), 0.25) for c, v in ANSI_BASIC.items()}}
    grid, fg, bold = [], None, False
    for line in text.replace("\r", "").split("\n"):
        row, i = [], 0
        while i < len(line):
            m = re.match(r"\x1b\[([0-9;?]*)([A-Za-z])", line[i:])
            if m:
                if m.group(2) == "m":
                    codes = [int(c) for c in m.group(1).split(";") if c.isdigit()] or [0]
                    j = 0
                    while j < len(codes):
                        c = codes[j]
                        if c == 0:
                            fg, bold = None, False
                        elif c == 1:
                            bold = True
                        elif c in basic:
                            fg = basic[c]
                        elif c == 38 and j + 4 < len(codes) and codes[j + 1] == 2:
                            fg = tuple(codes[j + 2:j + 5]); j += 4
                        elif c == 38 and j + 2 < len(codes) and codes[j + 1] == 5:
                            fg = _xterm256(codes[j + 2]); j += 2
                        elif c == 39:
                            fg = None
                        j += 1
                i += len(m.group(0))
                continue
            row.append([line[i], fg if line[i] != " " else None, None])
            i += 1
        grid.append(row)
    while grid and not grid[-1]:
        grid.pop()
    W = max((len(r) for r in grid), default=1)
    return [r + [[" ", None, None]] * (W - len(r)) for r in grid] or [[[" ", None, None]]]

def _xterm256(n):
    if n < 16:
        base = list(ANSI_BASIC.values())
        return base[n % 8] if n < 8 else mix(base[n % 8], (255, 255, 255), 0.25)
    if n < 232:
        n -= 16
        return tuple(55 + 40 * v if v else 0 for v in (n // 36, (n // 6) % 6, n % 6))
    v = 8 + (n - 232) * 10
    return (v, v, v)

def distro_logo(small=False):
    if not shutil.which("fastfetch"):
        raise RuntimeError("fastfetch is not installed")
    args = ["fastfetch", "--pipe", "false", "-s", "none"] + (["--logo-type", "small"] if small else [])
    r = subprocess.run(args, capture_output=True, text=True, timeout=20)
    txt = re.sub(r"\x1b\[\?\d+[hl]", "", r.stdout)
    txt = re.sub(r"\x1b\[\d*[ABCDG]", "", txt)
    return _trim(parse_ansi(txt.rstrip("\n")))

def pad(grid):
    W = max(len(r) for r in grid)
    return [r + [[" ", None, None]] * (W - len(r)) for r in grid]


# ------------------------------------------------------------ animation effects
EFFECTS = {"none": "None", "decode": "Decode (scrambled → sharp)", "scan": "Scan line", "rain": "Rain (falls into place)",
           "glitch": "Glitch", "typewriter": "Typewriter", "shimmer": "Shimmer (light sweep)", "wave": "Colour wave",
           "pulse": "Pulse"}
LOOPING = {"shimmer", "wave", "pulse"}
GLYPHS = "!<>-_\\/[]{}=+*^?#%&@$~:;"

def _bright(c, k):
    return mix(c, (255, 255, 255), k) if c else c

def animate(grid, effect="decode", seconds=1.6, fps=24, colors=None, seed=7):
    """List of frames (grids). The last frame is always the plain logo."""
    grid = pad(grid)
    if effect == "none" or seconds <= 0:
        return [grid]
    rnd = random.Random(seed)
    H, W = len(grid), len(grid[0])
    n = max(2, int(seconds * fps))
    blank = lambda: [[[" ", None, None] for _ in range(W)] for _ in range(H)]
    delay = [[rnd.random() for _ in range(W)] for _ in range(H)]
    coldelay = [rnd.random() * 0.45 for _ in range(W)]
    frames = []
    for f in range(n):
        t = f / (n - 1)
        out = blank()
        for y in range(H):
            for x in range(W):
                ch, fg, bg = grid[y][x]
                on = ch != " " or bg
                if effect == "decode":
                    settle = x / max(1, W - 1) * 0.65 + delay[y][x] * 0.3
                    if on and t < settle:
                        out[y][x] = [rnd.choice(GLYPHS), _bright(fg, 0.5) if fg else (200, 200, 200), None] if t > settle - 0.55 else [" ", None, None]
                    else:
                        out[y][x] = [ch, fg, bg]
                elif effect == "scan":
                    line = t * (H + 2) - 1
                    if y < line - 0.5:
                        out[y][x] = [ch, fg, bg]
                    elif y < line + 0.5 and on:
                        out[y][x] = [ch, _bright(fg, 0.8) or (255, 255, 255), None]
                elif effect == "typewriter":
                    k = (y * W + x) / max(1, H * W - 1)
                    if k <= t * 1.02:
                        out[y][x] = [ch, fg, bg]
                elif effect == "glitch":
                    if t > 0.85 or rnd.random() > (1 - t) * 0.9:
                        out[y][x] = [ch, fg, bg]
                    else:
                        out[y][x] = [ch, rnd.choice([(255, 60, 120), (60, 230, 255), fg or (255, 255, 255)]) if on else None, None]
                elif effect == "shimmer":
                    band = -0.3 + t * 1.6
                    d = abs((x / max(1, W - 1) + y / max(1, H - 1)) / 2 - band)
                    out[y][x] = [ch, _bright(fg, max(0, 1 - d / 0.14) * 0.85) if fg else fg, bg]
                elif effect == "pulse":
                    k = 0.5 + 0.5 * math.cos(t * 2 * math.pi)
                    out[y][x] = [ch, mix(fg, (0, 0, 0), (1 - k) * 0.55) if fg else fg, bg]
                elif effect == "wave":
                    cs = [hex_rgb(c) for c in (colors or ["#7aa2f7", "#bb9af7", "#f7768e"])]
                    ph = (x / max(1, W) + y / max(1, H) * 0.4 - t) % 1
                    k = ph * len(cs)
                    out[y][x] = [ch, mix(cs[int(k) % len(cs)], cs[(int(k) + 1) % len(cs)], k % 1) if on and ch != " " else None, bg]
                else:
                    out[y][x] = [ch, fg, bg]
        if effect == "rain":
            for x in range(W):
                p = max(0.0, min(1.0, (t - coldelay[x]) / 0.5))
                e = 1 - (1 - p) ** 3
                for y in range(H):
                    ch, fg, bg = grid[y][x]
                    if ch == " " and not bg:
                        continue
                    yy = round(y - (1 - e) * (y + 2 + delay[y][x] * 3))
                    if 0 <= yy < H and p > 0:
                        out[yy][x] = [ch, _bright(fg, (1 - e) * 0.6) if fg else fg, bg]
        frames.append(out)
    if effect not in LOOPING:
        frames.append(grid)
    else:
        frames[-1] = grid
    return frames

def to_ansi(grid, width=None):
    """Grid -> list of ANSI lines, each exactly `width` cells wide."""
    W = width or max(len(r) for r in grid)
    lines = []
    for row in grid:
        parts, cur = [], None
        for x in range(W):
            ch, fg, bg = row[x] if x < len(row) else (" ", None, None)
            key = (fg, bg) if ch != " " or bg else (None, None)
            if key != cur:
                codes = ["0"]
                if key[0]:
                    codes.append("38;2;%d;%d;%d" % key[0])
                if key[1]:
                    codes.append("48;2;%d;%d;%d" % key[1])
                parts.append("\x1b[" + ";".join(codes) + "m")
                cur = key
            parts.append(ch)
        parts.append("\x1b[0m")
        lines.append("".join(parts))
    return lines

def visible_len(s):
    return len(re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", s))
