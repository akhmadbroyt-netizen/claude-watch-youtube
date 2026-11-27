#!/usr/bin/env python3
"""
Setup helper for Claude Watch YouTube.

  python scripts/setup.py --whoami                 # username (for the greeting)
  python scripts/setup.py --init                   # create .env from .env.example (keeps existing)
  python scripts/setup.py --set KEY=VALUE [...]    # write values into .env (e.g. GEMINI_API_KEY=...)
  python scripts/setup.py --install                # pip install requirements (+ agent-reach)
  python scripts/setup.py --check                  # verify everything, incl. a tiny Gemini call
"""
from __future__ import annotations

import argparse
import getpass
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
EXAMPLE = ROOT / ".env.example"


def whoami() -> str:
    for cmd in (["git", "config", "--global", "user.name"], ["gh", "api", "user", "-q", ".login"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
            if out:
                return out
        except Exception:
            pass
    try:
        return getpass.getuser()
    except Exception:
        return "do'stim"


def read_env() -> dict:
    d = {}
    if ENV.exists():
        for line in ENV.read_text("utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip().strip('"')
    return d


def init_env():
    if ENV.exists():
        print(f".env allaqachon bor: {ENV}")
    else:
        shutil.copy(EXAMPLE, ENV)
        print(f".env yaratildi: {ENV}")


def set_vals(pairs: list[str]):
    init_env() if not ENV.exists() else None
    lines = ENV.read_text("utf-8").splitlines()
    for pair in pairs:
        k, v = pair.split("=", 1)
        k = k.strip()
        found = False
        for i, line in enumerate(lines):
            if line.split("=", 1)[0].strip() == k and not line.lstrip().startswith("#"):
                lines[i] = f"{k}={v}"
                found = True
        if not found:
            lines.append(f"{k}={v}")
        shown = v[:6] + "…" if "KEY" in k and len(v) > 8 else v
        print(f"{k}={shown}")
    ENV.write_text("\n".join(lines) + "\n", "utf-8")
    try:
        os.chmod(ENV, 0o600)
    except Exception:
        pass


def install():
    pip = [sys.executable, "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements.txt")]
    r = subprocess.run(pip)
    if r.returncode != 0:  # PEP 668 systems
        subprocess.run(pip + ["--break-system-packages"])
    print("Agent Reach o'rnatyapman (ixtiyoriy, internetni o'qish uchun)...")
    ar = [sys.executable, "-m", "pip", "install", "-q", "agent-reach"]
    if subprocess.run(ar).returncode != 0:
        subprocess.run(ar + ["--break-system-packages"])
    if shutil.which("agent-reach"):
        subprocess.run(["agent-reach", "install", "--env=auto"])
    print("O'rnatish tugadi.")


def check() -> int:
    env = read_env()
    ok = True

    def row(name, good, hint=""):
        nonlocal ok
        ok &= bool(good)
        print(f"  {'✅' if good else '❌'} {name}" + (f" — {hint}" if not good and hint else ""))

    print("Tekshiruv:")
    row("Python >= 3.9", sys.version_info >= (3, 9))
    for mod, pkg in (("google.genai", "google-genai"), ("yt_dlp", "yt-dlp"), ("dotenv", "python-dotenv")):
        try:
            __import__(mod)
            row(pkg, True)
        except ImportError:
            row(pkg, False, "python scripts/setup.py --install")
    print("  " + ("✅ ffprobe" if shutil.which("ffprobe") else "⚠️ ffprobe yo'q — lokal uzun videolar bo'linmaydi (ffmpeg o'rnating)"))
    print("  " + ("✅" if shutil.which("agent-reach") else "⚠️") + " agent-reach CLI" + ("" if shutil.which("agent-reach") else " yo'q (ixtiyoriy)"))
    key = env.get("GEMINI_API_KEY", "")
    row(".env: GEMINI_API_KEY", key and not key.startswith("your-"), "https://aistudio.google.com/apikey")
    vp = env.get("VAULT_PATH", "")
    row(".env: VAULT_PATH", vp and Path(os.path.expanduser(vp)).exists(), f"papka topilmadi: {vp!r}")
    if key and not key.startswith("your-"):
        try:
            from google import genai
            c = genai.Client(api_key=key)
            model = env.get("GEMINI_MODEL") or "gemini-3.6-flash"
            try:
                r = c.models.generate_content(model=model, contents="Reply with: OK")
            except Exception:
                model = "gemini-flash-latest"
                r = c.models.generate_content(model=model, contents="Reply with: OK")
            row(f"Gemini ulanishi ({model})", "OK" in (r.text or "").upper())
        except Exception as e:
            row("Gemini ulanishi", False, str(e)[:200])
    print("\nHammasi tayyor ✅" if ok else "\nYuqoridagi ❌ larni tuzating.")
    print(f"CW_DONE status={'ok' if ok else 'error'} check=1")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--whoami", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--set", nargs="+", metavar="KEY=VALUE")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.whoami:
        print(whoami())
    if a.init:
        init_env()
    if a.set:
        set_vals(a.set)
    if a.install:
        install()
    if a.check:
        sys.exit(check())
    if not any(vars(a).values()):
        ap.print_help()
