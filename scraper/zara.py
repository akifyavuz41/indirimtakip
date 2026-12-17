"""Zara Türkiye.

Doğrulanan yapı (16.12.2026, tarayıcıdan bakıldı):
  - {BASE}/categories?ajax=true  -> {"categories": [{id, key, name, sectionName, subcategories, layout, redirectCategoryId}]}
  - {BASE}/category/{id}/products?ajax=true -> productGroups[].elements[].commercialComponents[]
      price kuruş cinsinden (559000 = 5.590,00 TL), name, seo{keyword, seoProductId, discernProductId},
      detail.colors[].xmedia[].url (içinde {width} yer tutucusu var)
  - İndirimli üründe beklenen alan: oldPrice (ürün ve/veya renk düzeyinde).
"""
from __future__ import annotations

from .common import (Product, ScrapeError, categorize, cents, is_excluded, is_sale, is_woman,
                     tr_capitalize)

BASE = "https://www.zara.com/tr/tr"
MAX_CATEGORIES = 60
IMAGE_WIDTH = "563"


def _walk(cats, path):
    for c in cats or []:
        yield c, path
        yield from _walk(c.get("subcategories"), path + [c])


def _label(c) -> str:
    return f"{c.get('name', '')} {c.get('key', '')}"


def _usable(c, path) -> bool:
    attrs = c.get("attributes") or {}
    if attrs.get("isDivider") or attrs.get("isTitle"):
        return False
    if c.get("layout") not in (None, "products-category-view"):
        return False
    return not any(is_excluded(_label(x)) for x in path[1:] + [c])


def pick_categories(data: dict) -> tuple[list[int], bool, dict[int, str]]:
    """Kadın bölümündeki indirim kategorilerini, yoksa tüm 'tümünü gör' kategorilerini seçer.

    Dönüş: (kategori id listesi, indirim kategorisi bulundu mu, id -> kategori adları)
    """
    roots = [c for c in data.get("categories", [])
             if c.get("sectionName") == "WOMAN" or is_woman(c.get("name"))]
    if not roots:
        raise ScrapeError("Kadın kategorisi bulunamadı")
    root = roots[0]
    nodes = list(_walk(root.get("subcategories"), [root]))

    ids: list[int] = []
    labels: dict[int, str] = {}

    def add(c, path):
        cid = c.get("redirectCategoryId") or c.get("id")
        if cid and cid not in ids:
            ids.append(cid)
            # En özelden genele: "KABAN" > "ÖZEL FİYATLAR" (kategori tahmini için)
            labels[cid] = " ".join(x.get("name", "") for x in reversed(path[1:] + [c]))

    # 1) Adı veya anahtarı indirim çağrıştıran kategoriler ve alt kategorileri
    for c, path in nodes:
        if is_sale(_label(c)) and _usable(c, path):
            add(c, path)
            for sub, sub_path in _walk(c.get("subcategories"), path + [c]):
                if _usable(sub, sub_path):
                    add(sub, sub_path)
    if ids:
        return ids[:MAX_CATEGORIES], True, labels

    # 2) İndirim dönemi değilse: koleksiyonun 'tümünü gör' ve yaprak kategorileri
    for c, path in nodes:
        if not _usable(c, path):
            continue
        key = c.get("key") or ""
        if key.endswith("VER_TODO") or (not c.get("subcategories") and c.get("menuLevel") == 3):
            add(c, path)
    return ids[:MAX_CATEGORIES], False, labels


def _image(*objs) -> str | None:
    for obj in objs:
        for m in (obj or {}).get("xmedia") or []:
            if m.get("type") == "image" and m.get("url"):
                return m["url"].replace("{width}", IMAGE_WIDTH)
    return None


def parse_products(data: dict, context: str = ""):
    """context: ürünün bulunduğu kategorinin adı (kategori tahmini için)."""
    for group in data.get("productGroups") or []:
        for el in group.get("elements") or []:
            for comp in el.get("commercialComponents") or []:
                if comp.get("type") != "Product":
                    continue
                if comp.get("sectionName") not in (None, "WOMAN"):
                    continue
                price, old = comp.get("price"), comp.get("oldPrice")
                colors = (comp.get("detail") or {}).get("colors") or []
                chosen = colors[0] if colors else None
                for col in colors:
                    if col.get("oldPrice") and col.get("price"):
                        chosen, price, old = col, col["price"], col["oldPrice"]
                        break
                price, old = cents(price), cents(old)
                if not price or not old or old <= price:
                    continue
                seo = comp.get("seo") or {}
                if seo.get("keyword") and seo.get("seoProductId"):
                    url = f"{BASE}/{seo['keyword']}-p{seo['seoProductId']}.html"
                    if seo.get("discernProductId"):
                        url += f"?v1={seo['discernProductId']}"
                else:
                    url = f"{BASE}/search?searchTerm={comp.get('name', '')}"
                yield Product(
                    id=f"zara-{comp.get('id')}",
                    brand="zara",
                    name=tr_capitalize(comp.get("name")),
                    url=url,
                    image=_image(chosen, comp),
                    price=price,
                    old_price=old,
                    # Ürün adı > ürün ailesi (DRESS, COAT…) > kategori adı
                    category=categorize(comp.get("name"), comp.get("familyName"),
                                        comp.get("subfamilyName"), context),
                    sizes=None,  # Zara liste API'si beden/stok vermiyor
                )


async def scrape(page, fetch_json, log):
    await page.goto(f"{BASE}/", wait_until="domcontentloaded", timeout=60_000)
    await page.wait_for_timeout(3000)
    cats = await fetch_json(page, f"{BASE}/categories?ajax=true")
    ids, sale_found, labels = pick_categories(cats)
    log(f"zara: {len(ids)} kategori (indirim kategorisi {'var' if sale_found else 'yok'})")
    products: dict[str, Product] = {}
    for cid in ids:
        try:
            data = await fetch_json(page, f"{BASE}/category/{cid}/products?ajax=true")
        except ScrapeError as e:
            log(f"zara: kategori {cid} atlandı: {e}")
            continue
        for p in parse_products(data, labels.get(cid, "")):
            products.setdefault(p.id, p)
        await page.wait_for_timeout(400)
    note = "indirim bölümü" if sale_found else "indirim bölümü yok, tüm koleksiyon tarandı"
    return list(products.values()), note
