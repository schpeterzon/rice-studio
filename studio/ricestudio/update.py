"""Self-update from the GitHub repo.

install.sh writes app/version.json: the commit and branch that were installed and, when it ran from a
git checkout, that checkout's path. Checking for updates fetches in that checkout (so it works for a
private repo with the credentials git already has) and compares the installed commit with the branch
on GitHub. Updating fast-forwards the checkout when it is clean, otherwise it exports the new version
with `git archive` and leaves the checkout alone; either way it then runs install.sh again.
Installs that did not come from a checkout fall back to GitHub's public API and tarballs.
"""
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path

from . import core

APP_DIR = Path(__file__).resolve().parent.parent           # ~/.local/share/rice-studio/app when installed
VERSION_FILE = APP_DIR / "version.json"
DEFAULT_REPO = "schpeterzon/rice-studio"
UA = {"User-Agent": "rice-studio-updater", "Accept": "application/vnd.github+json"}
GIT_ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="true", SSH_ASKPASS="true", GCM_INTERACTIVE="never")


class UpdateError(RuntimeError):
    pass


def installed():
    try:
        return json.loads(VERSION_FILE.read_text())
    except (OSError, ValueError):
        return {}


def short(sha):
    return (sha or "")[:7] or "unknown"


def _git(src, *args, timeout=60):
    try:
        r = subprocess.run(["git", "-C", str(src), *args], capture_output=True, text=True, timeout=timeout, env=GIT_ENV)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise UpdateError(f"git {args[0]}: {e}")
    if r.returncode:
        raise UpdateError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else f"git {args[0]} failed")
    return r.stdout.strip()


def _checkout(v):
    src = v.get("source")
    if src and Path(src, ".git").exists() and shutil.which("git"):
        return Path(src)
    return None


def _api(path):
    req = urllib.request.Request(f"https://api.github.com/repos/{path}", headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read())
    except Exception as e:
        raise UpdateError(f"GitHub: {e}")


def check():
    """{'current', 'latest', 'branch', 'changes': [subject, …], 'available': bool, 'how': 'git'|'tarball'}"""
    v = installed()
    if not v:
        raise UpdateError("This install doesn't know its version. Run install.sh from a git checkout once.")
    cur, branch = v.get("commit", ""), v.get("branch") or "main"
    src = _checkout(v)
    if src:
        _git(src, "fetch", "--quiet", "origin", branch, timeout=90)
        latest = _git(src, "rev-parse", f"origin/{branch}")
        changes = []
        if cur and cur != latest:
            try:
                changes = _git(src, "log", "--format=%s", f"{cur}..{latest}").splitlines()
            except UpdateError:
                changes = _git(src, "log", "-5", "--format=%s", latest).splitlines()
        return {"current": cur, "latest": latest, "branch": branch, "changes": changes,
                "available": bool(latest and latest != cur and (changes or not cur)), "how": "git"}
    repo = v.get("repo") or DEFAULT_REPO
    latest = _api(f"{repo}/commits/{branch}")["sha"]
    changes = []
    if cur and cur != latest:
        try:
            changes = [c["commit"]["message"].splitlines()[0] for c in _api(f"{repo}/compare/{cur}...{latest}").get("commits", [])]
        except UpdateError:
            pass
    return {"current": cur, "latest": latest, "branch": branch, "changes": changes,
            "available": latest != cur, "how": "tarball"}


def _install(studio_dir, env, log):
    log("Installing…")
    r = subprocess.run(["bash", str(Path(studio_dir) / "install.sh")], capture_output=True, text=True, timeout=600,
                       env=dict(os.environ, **env))
    if r.returncode:
        raise UpdateError("install.sh failed: " + ((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1])
    return r.stdout


def _extract(arch, dest):
    with tarfile.open(arch) as tf:
        try:
            tf.extractall(dest, filter="data")
        except TypeError:          # Python without extraction filters
            tf.extractall(dest)


def apply(info, log=print):
    """Install info['latest']. Returns install.sh's output (it mentions when Plasma needs a restart)."""
    v, latest, branch = installed(), info["latest"], info["branch"]
    src = _checkout(v)
    meta = {"RICE_STUDIO_COMMIT": latest, "RICE_STUDIO_BRANCH": branch, "RICE_STUDIO_REPO": v.get("repo") or DEFAULT_REPO,
            "RICE_STUDIO_SOURCE": v.get("source") or ""}
    if src:
        clean = not _git(src, "status", "--porcelain", "--untracked-files=no")
        on_branch = _git(src, "rev-parse", "--abbrev-ref", "HEAD") == branch
        head = _git(src, "rev-parse", "HEAD")
        ff = subprocess.run(["git", "-C", str(src), "merge-base", "--is-ancestor", head, latest], env=GIT_ENV).returncode == 0
        if clean and on_branch and ff:
            log(f"Updating {src} to {short(latest)}…")
            _git(src, "merge", "--ff-only", "--quiet", latest)
            return _install(src / "studio", meta, log)
        log("Your checkout has local changes, so the update is installed from a fresh copy and the checkout is left alone…")
        tmp = Path(tempfile.mkdtemp(prefix="rice-studio-update-"))
        try:
            arch = tmp / "src.tar"
            _git(src, "archive", "--format=tar", "-o", str(arch), latest)
            _extract(arch, tmp / "src")
            return _install(tmp / "src" / "studio", meta, log)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    # no checkout: public tarball from GitHub
    repo = meta["RICE_STUDIO_REPO"]
    tmp = Path(tempfile.mkdtemp(prefix="rice-studio-update-"))
    try:
        log(f"Downloading {short(latest)}…")
        req = urllib.request.Request(f"https://codeload.github.com/{repo}/tar.gz/{latest}", headers=UA)
        arch = tmp / "src.tar.gz"
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(arch, "wb") as f:
                shutil.copyfileobj(r, f)
        except Exception as e:
            raise UpdateError(f"download failed: {e}")
        _extract(arch, tmp / "src")
        top = next((tmp / "src").iterdir())
        return _install(top / "studio", meta, log)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def needs_plasma_restart(output):
    return "restart plasma" in (output or "").lower()


# ------------------------------------------------------------ settings (ui.json, shared with the skin)
def auto_check():
    try:
        return json.loads((core.DATA / "ui.json").read_text()).get("update_check", True)
    except (OSError, ValueError):
        return True


def set_auto_check(on):
    p = core.DATA / "ui.json"
    try:
        d = json.loads(p.read_text())
    except (OSError, ValueError):
        d = {}
    d["update_check"] = bool(on)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2))
