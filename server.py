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
