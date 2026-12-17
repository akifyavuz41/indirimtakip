"""Tüm markaları tarar ve docs/data.json dosyasını günceller.

Kullanım:
    python -m scraper.main                 # hepsi
    python -m scraper.main --brand zara    # tek marka
    python -m scraper.main --debug         # ham API yanıtlarını debug/ klasörüne de yaz
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import pathlib
import sys

from playwright.async_api import async_playwright

from . import inditex, zara
from .common import ScrapeError

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "docs" / "data.json"
DEBUG_DIR = ROOT / "debug"
BRAND_TIMEOUT = 8 * 60  # saniye

BRANDS = [
    ("zara", "Zara"),
    ("bershka", "Bershka"),
    ("pullandbear", "Pull&Bear"),
    ("stradivarius", "Stradivarius"),
]
# Otomatik erişime izin vermeyen siteler buraya eklenir: koruma aşılmaya çalışılmaz, sayfada not olarak görünür.
DISABLED: dict[str, str] = {}


def log(msg: str) -> None:
    print(msg, flush=True)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


class Fetcher:
    """Sayfanın içinden fetch() ile JSON çeker; tarayıcının kendi çerezleri kullanılır."""

    def __init__(self, brand: str, debug: bool):
        self.brand, self.debug, self.count = brand, debug, 0

    async def __call__(self, page, url: str):
        res = await page.evaluate(
            """async (u) => {
                try {
                    const r = await fetch(u, {credentials: 'include',
                        headers: {'Accept': 'application/json, text/plain, */*'}});
                    return {status: r.status, text: await r.text()};
                } catch (e) { return {status: 0, text: String(e)}; }
            }""",
            url,
        )
        short = url.split("?")[0][-70:]
        if res["status"] != 200:
            raise ScrapeError(f"HTTP {res['status']} ({short})")
        try:
            data = json.loads(res["text"])
        except json.JSONDecodeError:
            raise ScrapeError(f"JSON yerine başka bir sayfa geldi, muhtemelen engellendi ({short})")
        if self.debug and self.count < 8:
            self.count += 1
            out = DEBUG_DIR / self.brand
            out.mkdir(parents=True, exist_ok=True)
            (out / f"{self.count:02d}.json").write_text(
                json.dumps({"url": url, "data": data}, ensure_ascii=False)[:400_000], encoding="utf-8")
        return data


async def run_brand(browser, key: str, debug: bool):
    context = await browser.new_context(locale="tr-TR", timezone_id="Europe/Istanbul",
                                        viewport={"width": 1366, "height": 900})
    page = await context.new_page()
    fetch = Fetcher(key, debug)
    try:
        if key == "zara":
            coro = zara.scrape(page, fetch, log)
        else:
            coro = inditex.scrape(page, fetch, log, key)
        return await asyncio.wait_for(coro, timeout=BRAND_TIMEOUT)
    except Exception:
        if debug:
            out = DEBUG_DIR / key
            out.mkdir(parents=True, exist_ok=True)
            try:
                await page.screenshot(path=str(out / "hata.png"))
                (out / "hata.html").write_text(await page.content(), encoding="utf-8")
            except Exception:
                pass
        raise
    finally:
        await context.close()


def load_previous() -> dict:
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


async def main(only: str | None, debug: bool) -> int:
    prev = load_previous()
    prev_products = {p["id"]: p for p in prev.get("products", [])}
    prev_status = {b["key"]: b for b in prev.get("brands", [])}
    stamp = now_iso()

    statuses, products = [], []
    async with async_playwright() as pw:
        # Yerelde Playwright'ın kendi Chromium'u yoksa: CHROME_PATH=/usr/bin/google-chrome
        browser = await pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None)
        for key, name in BRANDS:
            if only and key != only:
                # tek marka çalıştırılıyorsa diğerlerinin eski verisi korunur
                products += [p for p in prev_products.values() if p["brand"] == key]
                if key in prev_status:
                    statuses.append(prev_status[key])
                continue
            if key in DISABLED:
                statuses.append({"key": key, "name": name, "status": "disabled",
                                 "message": DISABLED[key], "count": 0})
                continue
            log(f"== {name}")
            try:
                found, note = await run_brand(browser, key, debug)
                items = []
                for p in found:
                    d = p.to_dict()
                    d["first_seen"] = prev_products.get(p.id, {}).get("first_seen", stamp)
                    items.append(d)
                products += items
                statuses.append({"key": key, "name": name, "status": "ok", "message": note,
                                 "count": len(items), "last_ok": stamp})
                log(f"   {len(items)} indirimli ürün")
            except Exception as e:  # bir marka bozulursa diğerleri yine güncellenir
                msg = str(e) if isinstance(e, ScrapeError) else f"{type(e).__name__}: {e}"
                msg = msg.strip().splitlines()[0][:200] if msg.strip() else type(e).__name__
                old = [p for p in prev_products.values() if p["brand"] == key]
                products += old  # geçici hatada sayfa boşalmasın, son başarılı veri kalsın
                statuses.append({"key": key, "name": name, "status": "error", "message": msg,
                                 "count": len(old),
                                 "last_ok": prev_status.get(key, {}).get("last_ok")})
                log(f"   HATA: {msg}")
        await browser.close()

    products.sort(key=lambda p: (-p.get("discount", 0), p["price"]))
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps({"updated_at": stamp, "brands": statuses, "products": products},
                                    ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Toplam {len(products)} ürün yazıldı -> {DATA_FILE.relative_to(ROOT)}")
    ok = any(s["status"] == "ok" for s in statuses)
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", choices=[k for k, _ in BRANDS])
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()
    sys.exit(asyncio.run(main(args.brand, args.debug)))
