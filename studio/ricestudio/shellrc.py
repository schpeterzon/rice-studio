"""Keeps the user's own lines in ~/.zshrc when a preset brings another one.

STATE/zshrc.written is what Rice Studio wrote last ("base" below), whatever else is in the file is the user's. When the next
preset's file is much like the last one, the user's changes are made to it in the same places. Otherwise the lines they
added go to a block of their own at its end."""
import difflib, re, shutil

from . import core, fetch
from .rawconf import lines_of, text_of, write_text

ZSHRC, WRITTEN = core.HOME / ".zshrc", core.STATE / "zshrc.written"
HEADER = "# Managed by Rice Studio"
BEGIN, END = "# >>> Your own lines, kept by Rice Studio when you switch presets >>>", "# <<< Your own lines <<<"
_FETCH = re.compile(re.escape(fetch.BEGIN) + r".*?" + re.escape(fetch.END) + r"\n?", re.S)
_BLOCK = re.compile(re.escape(BEGIN) + r"\n(.*?)" + re.escape(END) + r"\n?", re.S)


def _split(text):
    """(the lines of a .zshrc, the lines of the user's block in it), without what Rice Studio adds by itself."""
    mine = [line for block in _BLOCK.findall(text) for line in lines_of(block)]
    text = _FETCH.sub("", _BLOCK.sub("", text))
    for old in fetch.LEGACY_ZSH:
        text = old.sub("", text)
    lines = [line for line in lines_of(text) if line != HEADER]
    while lines and not lines[-1].strip():
        lines.pop()
    return lines, mine

def template():
    return HEADER + "\n" + (core.RES / "zshrc").read_text()

def _shared(base, lines):
    """How much of base is still in lines, from 0 to 1."""
    base, have = [line for line in base if line.strip()], set(lines)
    return sum(line in have for line in base) / len(base) if base else 0

def _base_of(text, known):
    lines = _split(text)[0]
    if HEADER in text[:400] or "rice edition" in text[:200]:
        known = [*known, template()]
    return next((b for b in (_split(t)[0] for t in known) if _shared(b, lines) >= 0.5), None)

def _live_base(text):
    """What came from Rice Studio or from a preset in the ~/.zshrc in use; None when the file is the user's altogether."""
    lines, mine = _split(text)
    if mine and not lines or lines and WRITTEN.exists() and not text_of(WRITTEN).strip():
        return []       # the last preset had no .zshrc: all there is was added since then
    cli = core.PRESETS / (core.current_preset_id() or "-") / "cli"
    return _base_of(text, [text_of(f) for f in (WRITTEN, cli / "zshrc.base", cli / "zshrc")])

def _changes(old, new):
    return [o[1:] for o in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if o[0] != "equal"]

def _added(base, lines):
    return [line for _, _, c, d in _changes(base, lines) for line in lines[c:d] + [""]]

def _merge(base, mine, new):
    """new with the changes that lead from base to mine."""
    def script(to):
        add, gone = {}, set()
        for a, b, c, d in _changes(base, to):
            add[a] = to[c:d]
            gone.update(range(a, b))
        return add, gone
    (add1, gone1), (add2, gone2), out = script(new), script(mine), []
    for i in range(len(base) + 1):
        out += add1.get(i, []) + _missing_in(new, add2.get(i, []))
        if i < len(base) and i not in gone1 | gone2:
            out.append(base[i])
    return out

def _missing_in(new, lines):
    """lines without the ones that new has as well ("fi" and the like stay, they belong to something)."""
    have = set(new)
    return [line for line in lines if line not in have or not re.search(r"\S[\s=]+\S", line)]

def _parses(lines):
    zsh = core.find_zsh()
    return not zsh or core.run([str(zsh), "-fn"], input="\n".join(lines) + "\n").returncode == 0

def _pieces(lines):
    """Groups of lines that make sense on their own: split at blank lines, but not inside a function."""
    out, now, part = [], [], []
    for line in [*lines, ""]:
        if line.strip():
            part.append(line)
        elif part:
            now, part = now + ([""] if now else []) + part, []
            if _parses(now):
                out.append(now)
                now = []
    return out + [now] if now else out

def _without_look(base, lines, look):
    """lines without what a look added for itself: what carries its name and was not there before it."""
    if not (look and look.family):
        return lines
    before = set(lines_of(text_of(look.path / "cli/zshrc"))) if look.path else set()
    named = lambda line: look.family in line.lower() and line not in before
    out, end = [], 0
    for _, _, c, d in _changes(base, lines):
        out += lines[end:c]
        end = d
        if not any(map(named, lines[c:d])):
            out += lines[c:d]
            continue
        for piece in _pieces(lines[c:d]):
            rest = [line for line in piece if not named(line)]
            if len(rest) == len(piece) or _parses(rest):
                out += rest
    return out + lines[end:]

def _text(lines, mine, header):
    block = [BEGIN, *mine, END] if any(line.strip() for line in mine) else []
    return "\n".join([HEADER] * header + lines + [""] * bool(block) + block) + "\n"


def note(cli, look=None):
    """Next to the zshrc of a new preset or restore point: which part of it is not the user's own (zshrc.base), and what
    Rice Studio had written last (zshrc.written)."""
    if WRITTEN.exists():
        shutil.copy2(WRITTEN, cli / "zshrc.written")
    text = text_of(ZSHRC)
    base = _live_base(text)
    if base is not None:
        lines = _split(text)[0]
        rest = _without_look(base, lines, look)
        write_text(cli / "zshrc.base", "\n".join(base + [line for line in lines if line not in rest]) + "\n")

def restore(cli):
    """Exactly the file of a restore point."""
    shutil.copy2(cli / "zshrc", ZSHRC)
    if (cli / "zshrc.written").exists():
        shutil.copy2(cli / "zshrc.written", WRITTEN)
    else:
        WRITTEN.unlink(missing_ok=True)

def put(text, base=None, log=print, look=None):
    """Write a preset's .zshrc and keep the user's own lines. base: the part of text that was not their own when the preset
    was made. look: the look that leaves (see watch.Before), its lines leave with it."""
    new, block = _split(text)
    header, live = HEADER in text[:400], text_of(ZSHRC)
    base = _split(base)[0] if base else _base_of(text, []) or new
    old, result = _live_base(live), text
    if old is None and live.strip() and live != text:       # not from here: replaced as a whole, with a copy
        shutil.copy2(ZSHRC, core.HOME / ".zshrc.before-rice-studio")
        old = _split(live)[0] if _split(live)[1] else None      # but lines that were kept before stay
    if old is not None:
        was = _split(live)
        lines, mine = _without_look(old, was[0], look), _without_look([], was[1], look)
        added = {line for line in _added(old, lines) + mine if line.strip()}
        alike = min(_shared(old, base), _shared(base, old)) >= 0.8
        merged = _merge(old, lines, base) if alike else []
        if alike and (_parses(merged + mine) or not _parses(base)):
            result = live if (merged, mine) == was else _text(merged, mine, header)
        elif added != {line for line in _added(base, new) + block if line.strip()}:
            own = []
            for piece in _pieces(_missing_in(base, _added(old, lines))):
                if not _parses(piece):
                    piece = ["# This does not work on its own:"] + ["# " + line for line in piece]
                own += piece + [""]
            result = _text(base, own + mine, header)
        if added:
            log(f"Your own lines in .zshrc stay ({len(added)})")
    if not result.strip():      # there was none when the preset was made, and nothing of the user's own is in it
        ZSHRC.unlink(missing_ok=True)
        WRITTEN.unlink(missing_ok=True)
        return
    if result != live:
        write_text(ZSHRC, result)
    write_text(WRITTEN, "\n".join(base) + "\n")

def leave(look):
    """Take the lines of a look that leaves out of the file, for a preset that has none of its own."""
    text = text_of(ZSHRC)
    lines, mine = _split(text)
    rest = _without_look(_live_base(text) or [], lines, look), _without_look([], mine, look)
    if rest == (lines, mine):
        return
    if any(line.strip() for part in rest for line in part):
        write_text(ZSHRC, _text(*rest, HEADER in text[:400]))
    else:                       # there was no .zshrc before the look
        ZSHRC.unlink()
