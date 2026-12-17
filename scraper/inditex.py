"""Bershka, Pull&Bear ve Stradivarius (hepsi Inditex'in ortak 'itxrest' altyapısında).

Siteye gerçek tarayıcıyla girilir; sitenin kendi yaptığı itxrest isteklerinden mağaza (store),
katalog ve dil kimlikleri okunur. Sonra aynı API'den kategori ağacı ve ürünler alınır.

DİKKAT: Bu modüldeki uç nokta adresleri ve JSON alan adları Inditex sitelerinin bilinen
yapısına göre yazıldı, 16.12.2026'da canlı olarak doğrulanamadı. İlk GitHub çalıştırmasında
'debug' çıktısına bakıp gerekirse düzeltin (bkz. NOTES.md).
"""
from __future__ import annotations

import re

from .common import (Product, ScrapeError, categorize, cents, clean_size, is_excluded, is_sale,
                     is_woman, slugify, tr_capitalize, walk)

BRANDS = {
    "bershka": {
        "name": "Bershka", "base": "https://www.bershka.com",
        "start": "https://www.bershka.com/tr/h-woman.html", "static": "static.bershka.net",
    },
    "pullandbear": {
        "name": "Pull&Bear", "base": "https://www.pullandbear.com",
        "start": "https://www.pullandbear.com/tr/", "static": "static.pullandbear.net",
    },
    "stradivarius": {
        "name": "Stradivarius", "base": "https://www.stradivarius.com",
        "start": "https://www.stradivarius.com/tr/", "static": "static.e-stradivarius.net",
        "women_only": True,  # marka zaten kadın odaklı; kadın kökü bulunamazsa tüm ağaç kullanılır
    },
}
COUNTRY = "tr"
MAX_CATEGORIES = 50
MAX_PRODUCTS = 4000
BATCH = 50

STORE_RE = re.compile(r"/itxrest/\d+/catalog/store/(\d+)/(\d+)/")
LANG_RE = re.compile(r"[?&]languageId=(-?\d+)")


def _walk(cats, path):
    for c in cats or []:
        yield c, path
        yield from _walk(c.get("subcategories"), path + [c])


def _label(c) -> str:
    return " ".join(str(c.get(k) or "") for k in ("name", "nameEn", "key"))


def pick_categories(tree: dict, women_only: bool = False) -> tuple[list[int], bool, dict[int, str]]:
    top = tree.get("categories") or []
    roots = [c for c in top if is_woman(_label(c))]
    if roots:
        root_children, base_path = roots[0].get("subcategories"), [roots[0]]
    elif women_only:
        root_children, base_path = top, []
    else:
        raise ScrapeError("Kadın kategorisi bulunamadı")
    nodes = list(_walk(root_children, base_path))

    def usable(c, path):
        return not any(is_excluded(_label(x)) for x in path + [c])

    ids: list[int] = []
    labels: dict[int, str] = {}

    def add(c, path):
        cid = c.get("viewCategoryId") or c.get("id")
        if cid and cid not in ids:
            ids.append(cid)
            labels[cid] = " ".join(str(x.get("name") or "") for x in reversed(path[len(base_path):] + [c]))

    for c, path in nodes:
        if is_sale(_label(c)) and usable(c, path):
            add(c, path)
            for sub, sub_path in _walk(c.get("subcategories"), path + [c]):
                if usable(sub, sub_path):
                    add(sub, sub_path)
    if ids:
        return ids[:MAX_CATEGORIES], True, labels

    for c, path in nodes:
        if not c.get("subcategories") and usable(c, path):
            add(c, path)
    return ids[:MAX_CATEGORIES], False, labels


def _prices(obj) -> tuple[float | None, float | None]:
    """Ürün ağacındaki (beden/renk) fiyatlardan en ucuz indirimli fiyatı ve eski fiyatını seçer."""
    best: tuple[float, float] | None = None
    any_price = None
    for d in walk(obj):
        if "price" not in d:
            continue
        p = cents(d.get("price"))
        o = cents(d.get("oldPrice") or d.get("originalPrice"))
        if p is None:
            continue
        any_price = p if any_price is None else min(any_price, p)
        if o and o > p and (best is None or p < best[0]):
            best = (p, o)
    return best if best else (any_price, None)


def _image(obj, static_host: str) -> str | None:
    for d in walk(obj):
        for k in ("url", "deliveryUrl"):
            v = d.get(k)
            if isinstance(v, str) and v.startswith("http") and re.search(r"\.(jpe?g|webp|png)", v):
                return v.replace("{width}", "600")
    # Eski biçim: xmedia {path, xmediaItems[{medias[{idMedia}]}]}
    for d in walk(obj):
        if isinstance(d.get("path"), str) and d.get("xmediaItems"):
            for item in d["xmediaItems"]:
                for m in item.get("medias") or []:
                    if m.get("idMedia"):
                        return f"https://{static_host}/4/photos2{d['path']}/{m['idMedia']}2.jpg"
    return None


UNAVAILABLE = {"NOT_AVAILABLE", "HIDE", "HIDDEN", "OUT_OF_STOCK", "SOLD_OUT"}


def _sizes(obj) -> list[str] | None:
    """Stokta olan bedenler. Hiç beden kaydı yoksa None (bilgi yok)."""
    found, available = False, []
    for d in walk(obj):
        for size in d.get("sizes") or []:
            if not isinstance(size, dict):
                continue
            name = clean_size(size.get("name") or size.get("description"))
            if not name:
                continue
            found = True
            vis = str(size.get("visibilityValue") or size.get("availability") or "").upper()
            if vis in UNAVAILABLE or size.get("isBuyable") is False:
                continue
            if name not in available:
                available.append(name)
    return available if found else None


def parse_products(data: dict, brand: str, contexts: dict | None = None):
    """contexts: ürün id -> bulunduğu kategorinin adı (kategori tahmini için)."""
    cfg = BRANDS[brand]
    contexts = contexts or {}
    for p in data.get("products") or []:
        pid = p.get("id")
        summaries = p.get("bundleProductSummaries") or []
        src = summaries[0] if summaries else p
        section = str(src.get("sectionName") or p.get("sectionName") or "")
        if section and is_excluded(section):
            continue
        price, old = _prices(src)
        if (price is None or old is None) and src is not p:
            price, old = _prices(p)
        if not price or not old or old <= price:
            continue
        name = (p.get("name") or src.get("name") or "").strip()
        sizes = _sizes(src)
        if sizes is None and src is not p:
            sizes = _sizes(p)
        rel = src.get("productUrl") or p.get("productUrl")
        if isinstance(rel, str) and rel:
            url = rel if rel.startswith("http") else f"{cfg['base']}/{COUNTRY}/{rel.lstrip('/')}"
            if not url.endswith(".html") and "?" not in url:
                url += ".html"
        else:
            url = f"{cfg['base']}/{COUNTRY}/{slugify(name)}-c0p{pid}.html"
        yield Product(
            id=f"{brand}-{pid}", brand=brand, name=tr_capitalize(name), url=url,
            image=_image(src, cfg["static"]) or _image(p, cfg["static"]),
            price=price, old_price=old,
            category=categorize(name, contexts.get(str(pid), ""),
                                str((src.get("familyInfo") or {}).get("familyName") or "")),
            sizes=sizes,
        )


async def _first_json(page, fetch_json, urls: list[str]):
    last = None
    for u in urls:
        try:
            return await fetch_json(page, u)
        except ScrapeError as e:
            last = e
    raise last or ScrapeError("API yanıt vermedi")


async def scrape(page, fetch_json, log, brand: str):
    cfg = BRANDS[brand]
    seen: dict[str, str] = {}

    def on_request(req):
        u = req.url
        if "/itxrest/" not in u:
            return
        m = STORE_RE.search(u)
        if m and "store" not in seen:
            seen["store"], seen["catalog"] = m.group(1), m.group(2)
        lm = LANG_RE.search(u)
        if lm and "lang" not in seen:
            seen["lang"] = lm.group(1)

    page.on("request", on_request)
    await page.goto(cfg["start"], wait_until="domcontentloaded", timeout=60_000)
    for _ in range(15):
        if "store" in seen:
            break
        await page.wait_for_timeout(1000)
    if "store" not in seen:
        raise ScrapeError("Mağaza bilgisi alınamadı (site API isteği görülmedi)")
    s, c, lang = seen["store"], seen["catalog"], seen.get("lang", "-43")
    api = f"{cfg['base']}/itxrest"
    q = f"languageId={lang}&appId=1"
    log(f"{brand}: store={s} catalog={c} lang={lang}")

    tree = await _first_json(page, fetch_json, [
        f"{api}/2/catalog/store/{s}/{c}/category?{q}&typeCatalog=1",
        f"{api}/3/catalog/store/{s}/{c}/category?{q}&typeCatalog=1",
    ])
    cat_ids, sale_found, labels = pick_categories(tree, cfg.get("women_only", False))
    log(f"{brand}: {len(cat_ids)} kategori (indirim kategorisi {'var' if sale_found else 'yok'})")

    product_ids: list[int] = []
    contexts: dict[int, str] = {}
    for cid in cat_ids:
        try:
            d = await _first_json(page, fetch_json, [
                f"{api}/3/catalog/store/{s}/{c}/category/{cid}/product?{q}&showProducts=false",
                f"{api}/2/catalog/store/{s}/{c}/category/{cid}/product?{q}&showProducts=false",
            ])
        except ScrapeError as e:
            log(f"{brand}: kategori {cid} atlandı: {e}")
            continue
        ids = d.get("productIds") or [x.get("id") for x in d.get("products") or []]
        for pid in ids:
            if pid and pid not in product_ids:
                product_ids.append(pid)
                contexts[str(pid)] = labels.get(cid, "")
        if len(product_ids) >= MAX_PRODUCTS:
            break
        await page.wait_for_timeout(300)

    products: dict[str, Product] = {}
    for i in range(0, len(product_ids), BATCH):
        batch = ",".join(str(x) for x in product_ids[i:i + BATCH])
        try:
            d = await fetch_json(page, f"{api}/3/catalog/store/{s}/{c}/productsArray?productIds={batch}&{q}")
        except ScrapeError as e:
            log(f"{brand}: ürün grubu atlandı: {e}")
            continue
        for p in parse_products(d, brand, contexts):
            products.setdefault(p.id, p)
        await page.wait_for_timeout(300)

    if product_ids and not products and sale_found:
        log(f"{brand}: indirim kategorisinde ürün var ama fiyatlar okunamadı, alan adlarını kontrol edin")
    note = "indirim bölümü" if sale_found else "indirim bölümü yok, tüm kadın kategorileri tarandı"
    return list(products.values()), note
