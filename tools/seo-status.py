#!/usr/bin/env python3
"""Le a tabela de sitemaps do Search Console e imprime uma linha por sitemap."""
from __future__ import annotations

import asyncio
import re
import sys

PAINEL = ("https://search.google.com/search-console/sitemaps"
          "?resource_id=https%3A%2F%2Fenygnadev.github.io%2F")


async def main() -> int:
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        nav = await pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = nav.contexts[0]
        pg = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await pg.goto(PAINEL, wait_until="domcontentloaded")
        await pg.wait_for_timeout(7000)
        corpo = await pg.inner_text("body")
        i = corpo.find("Vídeos encontrados")
        tabela = corpo[i:] if i >= 0 else corpo
        verdes = 0
        for linha in tabela.splitlines():
            linha = linha.strip()
            if not linha.startswith("/"):
                continue
            campos = [c.strip() for c in re.split(r"\t+", linha) if c.strip()]
            print(" | ".join(campos))
            if "Sucesso" in linha or "Êxito" in linha:
                verdes += 1
        print(f"--- sitemaps com sucesso: {verdes}")
        return 0 if verdes else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
