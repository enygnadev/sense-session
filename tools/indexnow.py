#!/usr/bin/env python3
"""Submete as URLs do SENSE SESSION aos buscadores via IndexNow.

A chave do IndexNow e publica por desenho do protocolo: o buscador so aceita
a submissao se o arquivo <chave>.txt estiver servido no proprio host, o que
prova o controle do dominio. Nao ha segredo a proteger aqui.

Uso:
    python3 tools/indexnow.py            # so verifica, nao envia
    python3 tools/indexnow.py --submit   # envia aos tres endpoints
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

HOST = "enygnadev.github.io"
BASE = f"https://{HOST}/sense-session/"
KEY = "0dfea209bde9855cf55a2f1dfffcf7e1"
KEY_LOCATION = f"{BASE}{KEY}.txt"

URLS = [
    BASE,
    BASE + "llms.txt",
    BASE + "ai-answer.json",
    BASE + "entity.json",
    BASE + "sense-session.txt",
    BASE + "sense-session.md",
    BASE + "feed.xml",
    BASE + "sitemap.xml",
]

ENDPOINTS = [
    "https://api.indexnow.org/IndexNow",
    "https://www.bing.com/indexnow",
    "https://yandex.com/indexnow",
]

TIMEOUT = 25


def buscar(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:  # rede fora, DNS, etc.
        return 0, repr(e)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--submit", action="store_true", help="envia de fato")
    args = ap.parse_args()

    relatorio: dict[str, object] = {"host": HOST, "key_location": KEY_LOCATION}

    codigo, corpo = buscar(KEY_LOCATION)
    chave_ok = codigo == 200 and corpo.strip() == KEY
    relatorio["key_file"] = {"status": codigo, "matches": chave_ok}

    alvos = []
    for u in URLS:
        c, _ = buscar(u)
        alvos.append({"url": u, "status": c})
    relatorio["urls"] = alvos
    faltando = [a["url"] for a in alvos if a["status"] != 200]
    relatorio["missing"] = faltando

    if not args.submit:
        relatorio["submitted"] = False
        print(json.dumps(relatorio, indent=1, ensure_ascii=False))
        return 0 if chave_ok and not faltando else 1

    if not chave_ok:
        relatorio["submitted"] = False
        relatorio["error"] = "arquivo de chave ausente ou diferente; submissao abortada"
        print(json.dumps(relatorio, indent=1, ensure_ascii=False))
        return 1

    corpo_json = json.dumps(
        {"host": HOST, "key": KEY, "keyLocation": KEY_LOCATION,
         "urlList": [a["url"] for a in alvos if a["status"] == 200]}
    ).encode()

    envios = []
    for ep in ENDPOINTS:
        req = urllib.request.Request(
            ep, corpo_json, {"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                envios.append({"endpoint": ep, "status": r.status})
        except urllib.error.HTTPError as e:
            envios.append({"endpoint": ep, "status": e.code})
        except Exception as e:
            envios.append({"endpoint": ep, "status": 0, "error": repr(e)})
    relatorio["submitted"] = True
    relatorio["endpoints"] = envios

    print(json.dumps(relatorio, indent=1, ensure_ascii=False))
    aceito = [e for e in envios if e["status"] in (200, 202)]
    return 0 if aceito else 1


if __name__ == "__main__":
    sys.exit(main())
