#!/usr/bin/env python3
"""
Claude Watch YouTube — engine.

Gemini videoni to'liq "tomosha qiladi" (ovoz + kadrlar), Claude esa natijani
Obsidian vault'ga bilim bazasi qilib joylaydi.

Commands:
  cw.py channel <url> [--limit N] [--shorts] [--newest-first]   # kanal: eng eskidan eng yangiga
  cw.py video   <url>                                           # bitta YouTube video
  cw.py local   <file-or-folder>                                # lokal video(lar)
  cw.py synth   <source-slug>                                   # hammasidan bilim bazasi + playbook
  cw.py status  [source-slug]                                   # nima qilingan, nima qolgan
  cw.py list                                                    # vault'dagi barcha manbalar

Every run ends with a single line:  CW_DONE status=<ok|partial|error> ...
so an agent can wait for that line instead of polling.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import mimetypes
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:  # setup.py will tell the user
    pass

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpeg", ".mpg", ".wmv", ".flv", ".3gp"}
FALLBACK_MODELS = ["gemini-flash-latest", "gemini-2.5-flash"]


# ----------------------------------------------------------------- config
def cfg(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name)
    return v if v not in (None, "") else default


def vault_root() -> Path:
    vp = cfg("VAULT_PATH")
    if not vp:
        die("VAULT_PATH .env da yo'q. `python scripts/setup.py` ni ishga tushiring.")
    p = Path(os.path.expanduser(vp)) / cfg("VAULT_FOLDER", "Claude Watch")
    p.mkdir(parents=True, exist_ok=True)
    return p


def die(msg: str, code: int = 1):
    print(f"[cw] XATO: {msg}", file=sys.stderr)
    print(f"CW_DONE status=error msg={json.dumps(msg)}")
    sys.exit(code)


def log(msg: str):
    print(f"[cw {dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


def slugify(s: str, n: int = 80) -> str:
    s = re.sub(r"[\\/:*?\"<>|#^\[\]]", "", s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return (s[:n].rstrip(" .") or "untitled")


# ----------------------------------------------------------------- state
class State:
    def __init__(self, folder: Path):
        self.path = folder / ".cw-state.json"
        self.data = json.loads(self.path.read_text("utf-8")) if self.path.exists() else {"done": {}, "failed": {}}

    def is_done(self, vid: str) -> bool:
        return vid in self.data["done"]

    def mark(self, vid: str, note: str, title: str = ""):
        self.data["done"][vid] = {"note": note, "title": title, "at": dt.datetime.now().isoformat(timespec="seconds")}
        self.data["failed"].pop(vid, None)
        self.save()

    def fail(self, vid: str, err: str):
        self.data["failed"][vid] = {"err": err[:500], "at": dt.datetime.now().isoformat(timespec="seconds")}
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8")


# ----------------------------------------------------------------- gemini
_client = None


def client():
    global _client
    if _client is None:
        key = cfg("GEMINI_API_KEY")
        if not key or key.startswith("your-"):
            die("GEMINI_API_KEY .env da yo'q. https://aistudio.google.com/apikey dan oling va .env ga yozing.")
        from google import genai
        _client = genai.Client(api_key=key)
    return _client


class QuotaHit(Exception):
    pass


class Fatal(Exception):
    """Bad API key / permission — stop the whole run."""


def generate(parts, *, max_retries: int = 4) -> str:
    """Call Gemini with model fallback + retry. Raises QuotaHit on daily quota."""
    from google.genai import types, errors

    res_map = {"low": types.MediaResolution.MEDIA_RESOLUTION_LOW,
               "medium": types.MediaResolution.MEDIA_RESOLUTION_MEDIUM,
               "high": types.MediaResolution.MEDIA_RESOLUTION_HIGH}
    conf = types.GenerateContentConfig(
        temperature=0.3,
        media_resolution=res_map.get(cfg("MEDIA_RESOLUTION", "medium"), res_map["medium"]),
    )
    models = [cfg("GEMINI_MODEL", "gemini-3.6-flash")] + FALLBACK_MODELS
    last = None
    for model in dict.fromkeys(models):
        for attempt in range(max_retries):
            try:
                r = client().models.generate_content(model=model, contents=[types.Content(role="user", parts=parts)], config=conf)
                text = (r.text or "").strip()
                if text:
                    return text
                last = RuntimeError("bo'sh javob")
            except errors.ClientError as e:
                last = e
                code = getattr(e, "code", None)
                msg = str(e).lower()
                if "api key" in msg or "api_key" in msg or code in (401, 403) and "permission" in msg:
                    raise Fatal("GEMINI_API_KEY noto'g'ri yoki ruxsat yo'q. https://aistudio.google.com/apikey dan yangisini oling.")
                if code == 404 or "not found" in msg:
                    log(f"model {model} topilmadi → keyingisi")
                    break
                if code == 429:
                    if "per day" in msg or "daily" in msg or attempt == max_retries - 1:
                        raise QuotaHit(str(e))
                    wait = 30 * (attempt + 1)
                    log(f"429 limit, {wait}s kutaman...")
                    time.sleep(wait)
                    continue
                raise
            except errors.ServerError as e:
                last = e
                wait = 15 * (attempt + 1)
                log(f"server xato ({e}), {wait}s kutaman...")
                time.sleep(wait)
    raise RuntimeError(f"Gemini javob bermadi: {last}")


# ----------------------------------------------------------------- prompts
def watch_prompt(meta: dict, seg: tuple[int, int] | None, total_segs: int) -> str:
    lang = cfg("NOTES_LANG", "uz")
    lang_name = {"uz": "o'zbek (lotin)", "en": "English", "ru": "русский"}.get(lang, lang)
    seg_txt = ""
    if seg:
        seg_txt = (f"\nBu videoning {fmt_ts(seg[0])}–{fmt_ts(seg[1])} qismi "
                   f"({total_segs} qismdan biri). Faqat shu qismni tahlil qil, timestamplar videoning boshidan hisoblansin.\n")
    return f"""Sen bu videoni BOSHIDAN OXIRIGACHA diqqat bilan tomosha qilib, eshitib o'rganadigan talabasan.
Maqsad: videodagi BARCHA bilimni keyin boshqa AI agent (Claude) ishlata oladigan qilib to'liq yozib olish.
Video: "{meta.get('title','')}" — {meta.get('channel','')}  ({meta.get('upload_date','')}){seg_txt}

Faqat Markdown qaytar, {lang_name} tilida (atamalar va kod asl tilida qolsin). Bo'limlar aynan shunday:

## TL;DR
3-5 jumla: video nima haqida va asosiy xulosa.

## Asosiy g'oyalar
Har bir g'oya alohida bullet, qisqa izoh bilan.

## To'liq konspekt (timestamp bilan)
- [mm:ss] nima aytildi / ko'rsatildi — har 1-3 daqiqada kamida bitta nuqta. Hech narsani tashlab ketma.

## Ekranda ko'rsatilganlar (vizual)
Slaydlar, kod, diagramma, UI, demo, matn overlay, raqamlar — ekranda ko'ringan muhim narsalarni yoz (kodni to'liq ko'chir agar ko'rinsa).

## Ovoz va uslub
Kim gapiradi, ohang, musiqa/effektlar, montaj uslubi, hook qanday qurilgan.

## Qadamma-qadam qo'llanma
Videodagi bilimni amalda qo'llash uchun aniq qadamlar (agar mos bo'lsa).

## Raqamlar, faktlar, manbalar
Aytilgan aniq raqamlar, nomlar, vositalar, linklar.

## Iqtiboslar
Eng muhim 3-5 ta qisqa iqtibos [mm:ss] bilan.

## Atamalar lug'ati
atama — ma'nosi.

## Amaliy xulosalar (action items)
Tomoshabin nima qilishi kerak.

## Teglar
5-10 ta teg, #teg ko'rinishida, bitta qatorda.

Taxmin qilma: ko'rmagan/eshitmagan narsani yozma. Tushunarsiz joyni "(aniq emas)" deb belgila."""


def merge_prompt(meta: dict, parts_md: list[str]) -> str:
    joined = "\n\n---\n\n".join(f"### QISM {i+1}\n{p}" for i, p in enumerate(parts_md))
    return f"""Quyida bitta uzun videoning ("{meta.get('title','')}") qismma-qism konspektlari bor.
Ularni bitta to'liq konspektga birlashtir: xuddi shu bo'lim sarlavhalari bilan, takrorlarsiz,
timestamplarni saqlab, hech qanday ma'lumotni tushirib qoldirmasdan. Faqat Markdown qaytar.

{joined}"""


def synth_prompt(source: str, notes: list[tuple[str, str]]) -> str:
    joined = "\n\n=====\n\n".join(f"# {t}\n{b}" for t, b in notes)
    return f""""{source}" manbasidagi {len(notes)} ta video konspekti quyida (eskidan yangiga tartibda).
Bularning hammasidan bitta yaxlit BILIMLAR BAZASI yasab ber — boshqa AI agent shu faylni o'qib,
bu kanal/manbadagi bilimni to'liq ishlata olsin. Markdown, quyidagi bo'limlar:

## Umumiy xulosa
## Asosiy mavzular va tushunchalar  (har birida qaysi videolardan ekanini [[video nomi]] wikilink bilan ko'rsat)
## Metodlar, formulalar, frameworklar
## Qadamma-qadam playbook (bilimni amalda qo'llash)
## Vaqt o'tishi bilan nima o'zgardi (eski vs yangi videolar)
## Kontent uslubi va formulasi (hook, struktura, ovoz, vizual)
## Qarama-qarshiliklar va ochiq savollar
## Eng muhim 20 ta fakt/qoida
## Agent uchun ko'rsatma (bu bilimni qanday ishlatish kerak)

Video nomlarini [[...]] ichida aynan sarlavhadagidek yoz.

{joined}"""


# ----------------------------------------------------------------- helpers
def fmt_ts(s: int) -> str:
    s = int(s)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def segments(duration: int | None) -> list[tuple[int, int] | None]:
    chunk = int(cfg("CHUNK_MINUTES", "40")) * 60
    if not duration or duration <= chunk + 120:
        return [None]
    out, start = [], 0
    while start < duration:
        out.append((start, min(start + chunk, duration)))
        start += chunk
    return out


def watch(file_part_factory, meta: dict) -> str:
    """Watch full video (chunked if long) and return markdown notes."""
    from google.genai import types
    segs = segments(meta.get("duration"))
    results = []
    for i, seg in enumerate(segs):
        if seg:
            log(f"  qism {i+1}/{len(segs)}: {fmt_ts(seg[0])}–{fmt_ts(seg[1])}")
        part = file_part_factory()
        if seg:
            part.video_metadata = types.VideoMetadata(start_offset=f"{seg[0]}s", end_offset=f"{seg[1]}s")
        results.append(generate([part, types.Part(text=watch_prompt(meta, seg, len(segs)))]))
    if len(results) == 1:
        return results[0]
    log("  qismlarni birlashtiryapman...")
    return generate([types.Part(text=merge_prompt(meta, results))])


def write_note(folder: Path, idx: int | None, meta: dict, body: str, source_name: str) -> Path:
    vids = folder / "videos"
    vids.mkdir(parents=True, exist_ok=True)
    title = slugify(meta.get("title") or meta.get("id"))
    fname = f"{idx:03d} - {title}.md" if idx is not None else f"{title}.md"
    fm = {
        "type": "cw-video",
        "source": source_name,
        "title": meta.get("title"),
        "url": meta.get("url"),
        "video_id": meta.get("id"),
        "channel": meta.get("channel"),
        "upload_date": meta.get("upload_date"),
        "duration": fmt_ts(meta["duration"]) if meta.get("duration") else None,
        "order": idx,
        "watched_at": dt.datetime.now().isoformat(timespec="seconds"),
        "model": cfg("GEMINI_MODEL", "gemini-3.6-flash"),
    }
    lines = ["---"] + [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in fm.items() if v is not None] + ["---", ""]
    lines += [f"# {meta.get('title')}", "", f"Manba: [[{source_name}]]" + (f" · [YouTube]({meta['url']})" if meta.get("url") else ""), "", body.strip(), ""]
    path = vids / fname
    path.write_text("\n".join(lines), "utf-8")
    return path


def write_index(folder: Path, source_name: str, info: dict, items: list[dict], state: State):
    rows = []
    for it in items:
        d = state.data["done"].get(it["id"])
        if d:
            rows.append(f"- [x] [[{Path(d['note']).stem}]]")
        elif it["id"] in state.data["failed"]:
            rows.append(f"- [ ] ⚠️ {it.get('title')} — xato, qayta urinish kerak")
        else:
            rows.append(f"- [ ] {it.get('title')}")
    ids = {it["id"] for it in items}
    for vid, d in state.data["done"].items():  # videos added earlier via `video` command
        if vid not in ids:
            rows.append(f"- [x] [[{Path(d['note']).stem}]]")
    done = sum(1 for it in items if state.is_done(it["id"]))
    md = [
        "---", "type: cw-source", f"source: {json.dumps(source_name, ensure_ascii=False)}",
        f"url: {json.dumps(info.get('url',''))}", f"progress: \"{done}/{len(items)}\"",
        f"updated: {dt.datetime.now().isoformat(timespec='seconds')}", "---", "",
        f"# {source_name}", "",
        f"Progress: **{done}/{len(items)}** video ko'rildi (eskidan → yangiga).", "",
        "Bilim bazasi: [[" + f"{source_name} — Bilimlar bazasi" + "]] (`cw.py synth` bilan yangilanadi)", "",
        "## Videolar", *rows, "",
    ]
    (folder / f"{source_name}.md").write_text("\n".join(md), "utf-8")


# ----------------------------------------------------------------- youtube
def ydl_opts(extra=None):
    o = {"quiet": True, "no_warnings": True, "skip_download": True}
    if cfg("YTDLP_COOKIES_FROM_BROWSER"):
        o["cookiesfrombrowser"] = (cfg("YTDLP_COOKIES_FROM_BROWSER"),)
    o.update(extra or {})
    return o


def list_channel(url: str, shorts: bool) -> tuple[dict, list[dict]]:
    import yt_dlp
    base = re.sub(r"/(videos|shorts|streams|featured|playlists)/?$", "", url.rstrip("/"))
    is_playlist = "list=" in url
    tabs = [url] if is_playlist else [base + "/videos"] + ([base + "/shorts"] if shorts else [])
    info, items = {}, []
    with yt_dlp.YoutubeDL(ydl_opts({"extract_flat": "in_playlist"})) as y:
        for tab in tabs:
            try:
                d = y.extract_info(tab, download=False)
            except Exception as e:
                log(f"{tab} o'qilmadi: {e}")
                continue
            info = info or {"title": d.get("channel") or d.get("uploader") or d.get("title"), "url": base}
            ents = [e for e in (d.get("entries") or []) if e and e.get("id")]
            ents.reverse() if not is_playlist else None  # channel tabs are newest-first
            for e in ents:
                items.append({"id": e["id"], "title": e.get("title"),
                              "url": e.get("url") if str(e.get("url", "")).startswith("http") else f"https://www.youtube.com/watch?v={e['id']}",
                              "duration": e.get("duration"), "is_short": "/shorts" in tab})
    if not items:
        die("Kanaldan video topilmadi. Linkni tekshiring (masalan https://www.youtube.com/@nom).")
    return info, items


def video_meta(url: str) -> dict:
    import yt_dlp
    with yt_dlp.YoutubeDL(ydl_opts()) as y:
        d = y.extract_info(url, download=False)
    return {"id": d["id"], "title": d.get("title"), "url": f"https://www.youtube.com/watch?v={d['id']}",
            "channel": d.get("channel") or d.get("uploader"), "duration": d.get("duration"),
            "upload_date": fmt_date(d.get("upload_date")), "description": (d.get("description") or "")[:2000]}


def fmt_date(s):
    return f"{s[:4]}-{s[4:6]}-{s[6:]}" if s and len(s) == 8 else s


def yt_part(url: str):
    from google.genai import types
    return lambda: types.Part(file_data=types.FileData(file_uri=url, mime_type="video/*"))


def run_youtube_items(source_name: str, info: dict, items: list[dict], limit: int | None, numbered: bool = True):
    folder = vault_root() / slugify(source_name)
    folder.mkdir(parents=True, exist_ok=True)
    state = State(folder)
    todo = [(i + 1, it) for i, it in enumerate(items) if not state.is_done(it["id"])]
    if limit:
        todo = todo[:limit]
    log(f"{source_name}: jami {len(items)}, qilingan {len(items)-len([1 for it in items if not state.is_done(it['id'])])}, hozir {len(todo)} ta")
    write_index(folder, source_name, info, items, state)
    ok = fail = 0
    status = "ok"
    for n, (idx, it) in enumerate(todo, 1):
        log(f"[{n}/{len(todo)}] #{idx} {it.get('title')}")
        try:
            try:
                meta = video_meta(it["url"])
            except Exception as e:
                log(f"  metadata olinmadi ({e}), oddiy davom etaman")
                meta = {"id": it["id"], "title": it.get("title"), "url": it["url"], "duration": it.get("duration"), "channel": info.get("title")}
            body = watch(yt_part(meta["url"]), meta)
            p = write_note(folder, idx if numbered else None, meta, body, source_name)
            state.mark(it["id"], str(p.relative_to(folder)), meta.get("title") or "")
            ok += 1
        except Fatal as e:
            log(str(e)); status = "error"
            break
        except QuotaHit as e:
            log(f"Gemini kunlik limiti tugadi: {e}. Ertaga shu buyruqni qayta ishga tushiring — qolgan joydan davom etadi.")
            status = "partial"
            break
        except Exception as e:
            log(f"  XATO: {e}")
            state.fail(it["id"], str(e))
            fail += 1
        write_index(folder, source_name, info, items, state)
    write_index(folder, source_name, info, items, state)
    remaining = sum(1 for it in items if not state.is_done(it["id"]))
    if remaining and status == "ok":
        status = "partial"
    print(f"CW_DONE status={status} source={json.dumps(source_name, ensure_ascii=False)} watched={ok} failed={fail} remaining={remaining} folder={json.dumps(str(folder))}")


# ----------------------------------------------------------------- local
def local_part(path: Path):
    from google.genai import types
    c = client()
    log(f"  yuklayapman: {path.name} ({path.stat().st_size/1e6:.0f} MB)")
    f = c.files.upload(file=str(path), config={"mime_type": mimetypes.guess_type(path.name)[0] or "video/mp4"})
    while getattr(f.state, "name", str(f.state)) == "PROCESSING":
        time.sleep(5)
        f = c.files.get(name=f.name)
    if getattr(f.state, "name", str(f.state)) == "FAILED":
        raise RuntimeError("Gemini faylni qayta ishlay olmadi")
    return f, (lambda: types.Part(file_data=types.FileData(file_uri=f.uri, mime_type=f.mime_type)))


def probe_duration(path: Path) -> int | None:
    import shutil, subprocess
    if not shutil.which("ffprobe"):
        return None
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, timeout=60).stdout.strip()
        return int(float(out))
    except Exception:
        return None


def cmd_local(target: str, name: str | None):
    p = Path(os.path.expanduser(target)).resolve()
    if not p.exists():
        die(f"Topilmadi: {p}")
    files = sorted([f for f in p.rglob("*") if f.suffix.lower() in VIDEO_EXT]) if p.is_dir() else [p]
    if not files:
        die("Papkada video fayl yo'q.")
    source_name = name or (p.name if p.is_dir() else "Lokal videolar")
    folder = vault_root() / slugify(source_name)
    folder.mkdir(parents=True, exist_ok=True)
    state = State(folder)
    items = [{"id": f"local:{f.relative_to(p) if p.is_dir() else f.name}", "title": f.stem, "path": f} for f in files]
    info = {"title": source_name, "url": str(p)}
    ok = fail = 0
    status = "ok"
    for idx, it in enumerate(items, 1):
        if state.is_done(it["id"]):
            continue
        log(f"[{idx}/{len(items)}] {it['title']}")
        uploaded = None
        try:
            uploaded, factory = local_part(it["path"])
            meta = {"id": it["id"], "title": it["title"], "duration": probe_duration(it["path"]),
                    "channel": source_name, "upload_date": dt.date.fromtimestamp(it["path"].stat().st_mtime).isoformat()}
            body = watch(factory, meta)
            note = write_note(folder, idx if p.is_dir() else None, meta, body, source_name)
            state.mark(it["id"], str(note.relative_to(folder)), it["title"])
            ok += 1
        except Fatal as e:
            log(str(e)); status = "error"
            break
        except QuotaHit as e:
            log(f"Gemini limiti: {e}")
            status = "partial"
            break
        except Exception as e:
            log(f"  XATO: {e}")
            state.fail(it["id"], str(e))
            fail += 1
        finally:
            if uploaded is not None:
                try:
                    client().files.delete(name=uploaded.name)
                except Exception:
                    pass
        write_index(folder, source_name, info, items, state)
    write_index(folder, source_name, info, items, state)
    remaining = sum(1 for it in items if not state.is_done(it["id"]))
    print(f"CW_DONE status={'partial' if remaining else status} source={json.dumps(source_name, ensure_ascii=False)} watched={ok} failed={fail} remaining={remaining} folder={json.dumps(str(folder))}")


# ----------------------------------------------------------------- synth / status
def cmd_synth(source: str):
    from google.genai import types
    folder = vault_root() / slugify(source)
    notes_dir = folder / "videos"
    if not notes_dir.exists():
        die(f"{folder} da konspekt yo'q. Avval channel/local buyrug'ini ishga tushiring.")
    notes = []
    for f in sorted(notes_dir.glob("*.md")):
        txt = f.read_text("utf-8")
        body = txt.split("---", 2)[-1] if txt.startswith("---") else txt
        notes.append((f.stem, body))
    log(f"{len(notes)} ta konspektdan bilim bazasi yasayapman...")
    # ~1M token context; keep a safety cap and batch if needed
    cap = int(cfg("SYNTH_CHAR_BUDGET", "2400000"))
    batches, cur, size = [], [], 0
    for n in notes:
        if cur and size + len(n[1]) > cap:
            batches.append(cur); cur, size = [], 0
        cur.append(n); size += len(n[1])
    batches.append(cur)
    if len(batches) == 1:
        kb = generate([types.Part(text=synth_prompt(source, notes))])
    else:
        partial = [generate([types.Part(text=synth_prompt(source, b))]) for b in batches]
        kb = generate([types.Part(text=synth_prompt(source, [(f"Bo'lim {i+1}", p) for i, p in enumerate(partial)]))])
    out = folder / f"{slugify(source)} — Bilimlar bazasi.md"
    out.write_text("\n".join(["---", "type: cw-knowledge", f"source: {json.dumps(source, ensure_ascii=False)}",
                              f"videos: {len(notes)}", f"updated: {dt.datetime.now().isoformat(timespec='seconds')}", "---", "",
                              f"# {source} — Bilimlar bazasi", "", f"Manba: [[{slugify(source)}]]", "", kb, ""]), "utf-8")
    print(f"CW_DONE status=ok synth={json.dumps(str(out), ensure_ascii=False)} videos={len(notes)}")


def cmd_status(source: str | None):
    root = vault_root()
    folders = [root / slugify(source)] if source else [d for d in root.iterdir() if d.is_dir()]
    for f in folders:
        st = State(f)
        print(f"{f.name}: ko'rilgan={len(st.data['done'])} xato={len(st.data['failed'])}  kb={'bor' if list(f.glob('*Bilimlar bazasi.md')) else 'yoq'}")
    print("CW_DONE status=ok")


# ----------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Claude Watch YouTube")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("channel"); c.add_argument("url"); c.add_argument("--limit", type=int)
    c.add_argument("--shorts", action="store_true"); c.add_argument("--newest-first", action="store_true")
    c.add_argument("--name")
    v = sub.add_parser("video"); v.add_argument("url"); v.add_argument("--name")
    l = sub.add_parser("local"); l.add_argument("path"); l.add_argument("--name")
    s = sub.add_parser("synth"); s.add_argument("source")
    t = sub.add_parser("status"); t.add_argument("source", nargs="?")
    sub.add_parser("list")
    a = ap.parse_args()

    if a.cmd == "channel":
        info, items = list_channel(a.url, a.shorts)
        if a.newest_first:
            items.reverse()
        run_youtube_items(a.name or info.get("title") or "YouTube kanal", info, items, a.limit)
    elif a.cmd == "video":
        try:
            meta = video_meta(a.url)
        except Exception as e:
            m = re.search(r"(?:v=|youtu\.be/|shorts/|live/)([\w-]{11})", a.url)
            if not m:
                die(f"Video ID topilmadi: {e}")
            log(f"metadata olinmadi, ID bilan davom etaman ({m.group(1)})")
            meta = {"id": m.group(1), "title": m.group(1), "url": f"https://www.youtube.com/watch?v={m.group(1)}"}
        name = a.name or meta.get("channel") or "YouTube"
        run_youtube_items(name, {"title": name, "url": a.url}, [{"id": meta["id"], "title": meta["title"], "url": meta["url"], "duration": meta.get("duration")}], None, numbered=False)
    elif a.cmd == "local":
        cmd_local(a.path, a.name)
    elif a.cmd == "synth":
        cmd_synth(a.source)
    elif a.cmd in ("status", "list"):
        cmd_status(getattr(a, "source", None))


if __name__ == "__main__":
    main()
