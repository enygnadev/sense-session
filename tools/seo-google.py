#!/usr/bin/env python3
"""Opera o Google Search Console do enygnadev.github.io sem supervisao.

Usa um Chrome proprio (perfil em ~/.chrome-seo) com porta de depuracao, para
nao mexer na janela de Chrome do dia a dia. O login no Google e feito uma vez,
por voce, nessa janela; depois disso o perfil fica salvo e as execucoes
seguintes sao automaticas.

    python3 ~/bin/seo-google.py                 # so le o estado
    python3 ~/bin/seo-google.py --enviar        # envia o sitemap
    python3 ~/bin/seo-google.py --indexar URL   # pede indexacao de uma URL
    python3 ~/bin/seo-google.py --enviar --indexar https://enygnadev.github.io/sense-session/

Armadilhas desta interface, descobertas apanhando dela:
  * `text=ENVIAR` casa primeiro com "Enviar comentario" na barra lateral e
    abre o painel de feedback do Google, que depois cobre a pagina inteira
    com um iframe e engole todos os cliques. Casar o texto EXATO do botao.
  * O campo certo do sitemap e o que tem aria-label "Insira o URL do sitemap";
    a pagina tem outros quatro inputs de texto.
  * O formulario quer o caminho relativo a propriedade, nao a URL inteira.
  * Depois de clicar em SOLICITAR INDEXACAO a confirmacao leva ~15 s.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

PERFIL = os.path.expanduser("~/.chrome-seo")
PORTA = 9222
PROPRIEDADE = "https://enygnadev.github.io/"
SITEMAP = "https://enygnadev.github.io/sense-session/sitemap.xml"
CAMINHO = SITEMAP[len(PROPRIEDADE):]          # o que o formulario espera
PAINEL = ("https://search.google.com/search-console/sitemaps"
          f"?resource_id={urllib.parse.quote(PROPRIEDADE, safe='')}")


def _cdp_vivo() -> bool:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/json/version", timeout=2)
        return True
    except Exception:
        return False


def abrir_chrome() -> None:
    if _cdp_vivo():
        return
    exe = (shutil.which("google-chrome") or shutil.which("google-chrome-stable")
           or shutil.which("chromium"))
    if not exe:
        sys.exit("Chrome nao encontrado no PATH")
    os.makedirs(PERFIL, exist_ok=True)
    subprocess.Popen(
        [exe, f"--remote-debugging-port={PORTA}", f"--user-data-dir={PERFIL}",
         "--no-first-run", "--no-default-browser-check", PAINEL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if _cdp_vivo():
            return
        time.sleep(0.5)
    sys.exit("Chrome subiu mas a porta de depuracao nao respondeu")


async def _campo(pg, rotulo: str):
    for el in await pg.query_selector_all("input"):
        if rotulo in (await el.get_attribute("aria-label") or ""):
            return el
    return None


async def _botao(pg, texto: str):
    for el in await pg.query_selector_all("button,[role=button]"):
        # texto exato: "ENVIAR" parcial casa com "Enviar comentario"
        if (await el.inner_text()).strip() == texto and await el.is_visible():
            return el
    return None


async def enviar_sitemap(pg) -> dict:
    campo = await _campo(pg, "Insira o URL do sitemap")
    if campo is None:
        return {"erro": "campo do sitemap nao encontrado"}
    await campo.click()
    await campo.fill(CAMINHO)
    await pg.wait_for_timeout(400)
    bot = await _botao(pg, "ENVIAR")
    if bot is None:
        return {"erro": "botao ENVIAR nao encontrado"}
    await bot.click(timeout=10000)
    await pg.wait_for_timeout(9000)
    corpo = await pg.inner_text("body")
    return {"sitemap": CAMINHO, "listado": CAMINHO in corpo}


async def pedir_indexacao(pg, url: str) -> dict:
    campo = await _campo(pg, "Inspecionar")
    if campo is None:
        return {"url": url, "erro": "campo de inspecao nao encontrado"}
    await campo.focus()
    await pg.keyboard.press("Control+a")
    await pg.keyboard.type(url)
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(22000)
    antes = await pg.inner_text("body")
    estado = ("indexada" if "O URL está no Google" in antes
              else "fora" if "não está no Google" in antes else "?")
    bot = await _botao(pg, "SOLICITAR INDEXAÇÃO")
    if bot is None:
        return {"url": url, "estado": estado, "solicitado": False,
                "erro": "botao de indexacao ausente"}
    await bot.click(timeout=10000)
    await pg.wait_for_timeout(25000)
    depois = await pg.inner_text("body")
    return {"url": url, "estado": estado,
            "solicitado": "Indexação solicitada" in depois,
            "cota_estourada": "excedeu" in depois}


async def operar(enviar: bool, indexar: list[str]) -> dict:
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        nav = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{PORTA}")
        ctx = nav.contexts[0]
        pg = next((p for p in ctx.pages if "search-console" in p.url),
                  ctx.pages[0] if ctx.pages else await ctx.new_page())
        # sempre partir do painel de sitemaps: o estado e lido dessa tela
        await pg.goto(PAINEL, wait_until="domcontentloaded")
        await pg.bring_to_front()
        await pg.wait_for_timeout(5000)

        corpo = await pg.inner_text("body")
        logado = "accounts.google.com" not in pg.url and "Sign in" not in corpo[:400]
        rel: dict = {"logado": logado, "sitemap_ja_listado": CAMINHO in corpo}
        if not logado:
            rel["acao"] = "Faca login na janela do Chrome que abriu e rode de novo."
            return rel

        if enviar and not rel["sitemap_ja_listado"]:
            rel["envio"] = await enviar_sitemap(pg)
        for u in indexar:
            rel.setdefault("indexacao", []).append(await pedir_indexacao(pg, u))
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(2000)
        return rel


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--enviar", action="store_true", help="envia o sitemap")
    ap.add_argument("--indexar", action="append", default=[], metavar="URL",
                    help="pede indexacao da URL (pode repetir)")
    args = ap.parse_args()
    abrir_chrome()
    rel = asyncio.run(operar(args.enviar, args.indexar))
    print(json.dumps(rel, indent=1, ensure_ascii=False))
    return 0 if rel.get("logado") else 2


if __name__ == "__main__":
    sys.exit(main())
