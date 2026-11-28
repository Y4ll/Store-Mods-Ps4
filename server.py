#!/usr/bin/env python3
"""Servidor para McStore (app PS4). Biblioteca estandar de Python 3.8+ (Pillow es opcional: miniaturas).

Endpoints:
  GET /browse?q=&page=1&sort=popular&cat=ID  -> {"page","pages","total","items":[...]}  (24 por pagina)
  GET /search?q=texto                        -> [...]  (compatibilidad con la app vieja)
  GET /detail/<id>                           -> {nombre, autor, descripcion completa, descargas, ...}
  GET /thumb/<id>?s=96|128|256                   -> imagen cruda para la PS4: "MCT1"+w+h+pixeles 0x80RRGGBB
  GET /download/<id>                         -> el .mcpack/.mcaddon/.mcworld (los .zip se convierten solos)
  GET /  y  PUT /up?name=x.mcpack            -> pagina para subir packs a files/ desde el navegador (telefono)
  GET /categories                            -> categorias de CurseForge (para filtrar)

Fuentes (combinables): carpeta files/, catalog.json y CurseForge (export CF_API_KEY=clave,
gratis en https://console.curseforge.com). Para las miniaturas:  pip install pillow
Uso:  python3 server.py [puerto]   (por defecto 8080)
"""
import html
import io
import json
import math
import os
import re
import shutil
import struct
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from PIL import Image
except ImportError:  # sin Pillow no hay miniaturas, todo lo demas funciona
    Image = None

HERE = os.path.dirname(os.path.abspath(__file__))
FILES_DIR = os.environ.get("MCSTORE_FILES", os.path.join(HERE, "files"))
CATALOG = os.environ.get("MCSTORE_CATALOG", os.path.join(HERE, "catalog.json"))
CACHE_DIR = os.environ.get("MCSTORE_CACHE", os.path.join(HERE, "cache"))
CF_KEY = os.environ.get("CF_API_KEY", "")
CF_BASE = os.environ.get("CF_API_BASE", "https://api.curseforge.com")
CF_GAME_ID = int(os.environ.get("CF_GAME_ID", "78022"))  # Minecraft Bedrock
PAGE_SIZE = 24
EXTS = (".mcpack", ".mcaddon", ".mcworld", ".mctemplate", ".zip", ".elf", ".pkg", ".bin")
PACK_EXTS = (".mcpack", ".mcaddon", ".mcworld", ".mctemplate")
SORTS = {"popular": (2, "desc"), "downloads": (6, "desc"), "updated": (3, "desc"),
         "new": (11, "desc"), "name": (4, "asc")}
UA = {"User-Agent": "McStore/1.1"}

POOL = ThreadPoolExecutor(max_workers=8)
_lock = threading.Lock()
MODS = {}       # id -> datos del mod (de CurseForge)
LOCALS = {}     # id -> ("file", ruta) | ("url", enlace)
_cache = {}     # clave -> (hora, valor)
_inflight = {}  # clave -> Event (evita trabajos repetidos)


def fold(s):
    """Texto a ASCII (la fuente de la app solo dibuja 32..126)."""
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if 32 <= ord(c) < 127 or c in "\n")


def cached(key, ttl, fn):
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    val = fn()
    with _lock:
        _cache[key] = (now, val)
    return val


def once(key, fn):
    """Si varios hilos piden lo mismo a la vez, solo uno trabaja; los demas esperan."""
    with _lock:
        ev = _inflight.get(key)
        mine = ev is None
        if mine:
            ev = _inflight[key] = threading.Event()
    if not mine:
        ev.wait(60)
        return None
    try:
        return fn()
    finally:
        with _lock:
            _inflight.pop(key, None)
        ev.set()


# ---------------------------------------------------------------- CurseForge

def cf_json(path, params=None):
    url = CF_BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers=dict(UA, **{"x-api-key": CF_KEY, "Accept": "application/json"}))
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def best_file(m):
    """Archivo mas nuevo que se pueda bajar fuera de CurseForge (si el autor lo bloquea, no hay)."""
    files = [f for f in (m.get("latestFiles") or []) if f.get("downloadUrl")]
    if not files:
        return None
    ok = [f for f in files if f.get("fileName", "").lower().endswith(EXTS)] or files
    return max(ok, key=lambda f: f.get("fileDate", ""))


def cf_item(m):
    f = best_file(m)
    if not f:
        return None
    MODS[m["id"]] = m
    name = f["fileName"]
    if name.lower().endswith(".zip"):
        name = name[:-4] + ".mcpack"
    authors = m.get("authors") or [{}]
    return {"id": "C%d" % m["id"], "name": fold(m["name"]), "summary": fold(m.get("summary", ""))[:190],
            "file": fold(name), "size": f.get("fileLength", 0), "author": fold(authors[0].get("name", "")),
            "dl": int(m.get("downloadCount", 0)), "upd": (m.get("dateModified") or "")[:10],
            "th": 1 if (m.get("logo") or {}).get("thumbnailUrl") else 0}


def cf_categories():
    def go():
        try:
            d = cf_json("/v1/categories", {"gameId": CF_GAME_ID, "classesOnly": "true"})["data"]
            return [{"id": str(c["id"]), "name": fold(c["name"])} for c in d]
        except Exception as e:
            print("CurseForge categorias:", e)
            return []
    return cached("cats", 86400, go) if CF_KEY else []


def cf_browse(q, page, sort, cat):
    if not CF_KEY:
        return [], 0
    field, order = SORTS.get(sort, SORTS["popular"])
    p = {"gameId": CF_GAME_ID, "pageSize": PAGE_SIZE, "index": (page - 1) * PAGE_SIZE,
         "sortField": field, "sortOrder": order}
    if q:
        p["searchFilter"] = q
    if cat:
        p["classId"] = cat

    def go():
        try:
            r = cf_json("/v1/mods/search", p)
        except Exception as e:
            print("CurseForge error:", e)
            return None
        return r

    r = cached("s:" + json.dumps(p, sort_keys=True), 600, go)
    if not r:
        return [], 0
    items = [i for i in (cf_item(m) for m in r["data"]) if i]
    for i in items:  # las miniaturas se preparan mientras la app dibuja la lista
        if i["th"]:
            POOL.submit(get_thumb, i["id"], 128)
    return items, int(r.get("pagination", {}).get("totalCount", len(items)))


# ---------------------------------------------------------------- fuentes locales

def local_items(q):
    out = []
    if os.path.isdir(FILES_DIR):
        for i, fname in enumerate(sorted(os.listdir(FILES_DIR))):
            path = os.path.join(FILES_DIR, fname)
            name = os.path.splitext(fname)[0]
            if not fname.lower().endswith(EXTS) or not os.path.isfile(path) or (q and q not in name.lower()):
                continue
            mid = "F%d" % i
            LOCALS[mid] = ("file", path)
            out.append({"id": mid, "name": fold(name), "summary": "Archivo local de la carpeta files/",
                        "file": fold(fname), "size": os.path.getsize(path), "author": "", "dl": 0, "upd": "",
                        "th": 1 if Image else 0})
    try:
        with open(CATALOG, encoding="utf-8") as f:
            cat = json.load(f)
    except (OSError, ValueError):
        cat = []
    for i, m in enumerate(cat):
        if not isinstance(m, dict) or not m.get("url"):
            continue
        if q and q not in (m.get("name", "") + " " + m.get("summary", "")).lower():
            continue
        mid = "L%d" % i
        LOCALS[mid] = ("url", m["url"])
        fname = m.get("file") or os.path.basename(urllib.parse.urlparse(m["url"]).path) or "descarga.mcpack"
        out.append({"id": mid, "name": fold(m.get("name", fname)), "summary": fold(m.get("summary", "")),
                    "file": fold(fname), "size": m.get("size", 0), "author": "", "dl": 0, "upd": "", "th": 0})
    return out


def browse(q, page, sort, cat):
    q = q.strip().lower()
    items, total = cf_browse(q, page, sort, cat)
    if page == 1 and not cat:
        items = local_items(q) + items
    pages = max(1, min(math.ceil(total / PAGE_SIZE), 400)) if total else 1
    return {"page": page, "pages": pages, "total": max(total, len(items)), "items": items}


# ---------------------------------------------------------------- miniaturas

def _pack(img, s):
    img = img.convert("RGBA")
    bg = Image.new("RGBA", img.size, (30, 38, 34, 255))
    bg.alpha_composite(img)
    img = bg.convert("RGB")
    w, h = img.size
    side = min(w, h)  # recorte cuadrado centrado
    img = img.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side))
    if side != s:
        img = img.resize((s, s), Image.LANCZOS)
    r, g, b = img.split()
    px = Image.merge("RGBA", (b, g, r, Image.new("L", (s, s), 0x80))).tobytes()  # 0x80RRGGBB little endian
    return b"MCT1" + struct.pack("<HH", s, s) + px


def _thumb_source(mid):
    """Bytes de la imagen original, o None."""
    if mid.startswith("C"):
        m = MODS.get(int(mid[1:]))
        if m is None:
            m = load_mod(int(mid[1:]))
        url = ((m or {}).get("logo") or {}).get("thumbnailUrl")
        if not url:
            return None
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
            return r.read(4_000_000)
    kv = LOCALS.get(mid)
    if kv and kv[0] == "file":  # el icono sale de dentro del propio .mcpack
        try:
            with zipfile.ZipFile(kv[1]) as z:
                for n in z.namelist():
                    if n.lower().endswith("pack_icon.png"):
                        return z.read(n)
        except Exception:
            pass
    return None


def get_thumb(mid, s):
    if Image is None or s not in (96, 128, 256):
        return None
    path = os.path.join(CACHE_DIR, "thumb", "%s_%d.bin" % (mid, s))
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()

    def work():
        try:
            src = _thumb_source(mid)
            if not src:
                return
            data = _pack(Image.open(io.BytesIO(src)), s)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
        except Exception as e:
            print("miniatura", mid, "fallo:", e)

    once("t:%s:%d" % (mid, s), work)
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    return None
