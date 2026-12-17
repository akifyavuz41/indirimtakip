"""Ayrıştırıcı testleri: python -m pytest -q

Zara örnekleri 16.12.2026'da canlı API'den görülen yapıya göre hazırlandı (oldPrice eklenerek).
Inditex (Bershka vb.) örnekleri bilinen yapıya göre hazırlandı, canlı doğrulanmadı.
"""
from scraper import inditex, zara
from scraper.common import cents, is_excluded, is_sale, norm


def test_helpers():
    assert norm("ÖZEL FİYATLAR") == "ozel fiyatlar"
    assert is_sale("ÖZEL FİYATLAR") and is_sale("İNDİRİM") and is_sale("%50'ye varan")
    assert not is_sale("ELBİSE | TULUM")
    assert is_excluded("ERKEK") and is_excluded("ZARA HOME") and not is_excluded("KADIN WOMAN")
    assert cents(559000) == 5590.0 and cents("129900") == 1299.0 and cents("1299.99") == 1299.99


ZARA_CATS = {"categories": [
    {"id": 1, "key": "I2024-MUJER", "name": "KADIN", "sectionName": "WOMAN", "subcategories": [
        {"id": 10, "key": "I2024-MUJER-COLECCION", "name": "KOLEKSİYON", "subcategories": [
            {"id": 11, "key": "I2024-MUJER-VESTIDOS", "name": "ELBİSE", "redirectCategoryId": 12, "menuLevel": 3,
             "subcategories": [{"id": 12, "key": "I2024-MUJER-VESTIDOS-VER_TODO", "name": "TÜMÜNÜ GÖR", "menuLevel": 4}]},
            {"id": 20, "key": "I2024-MUJER-PRECIOS", "name": "ÖZEL FİYATLAR", "menuLevel": 3, "subcategories": [
                {"id": 21, "key": "I2024-MUJER-PRECIOS-ABRIGOS", "name": "KABAN", "menuLevel": 4}]},
        ]},
        {"id": 30, "key": "DIVIDER", "name": "DIVIDER", "attributes": {"isDivider": True}},
    ]},
    {"id": 2, "key": "I2024-HOMBRE", "name": "ERKEK", "sectionName": "MAN", "subcategories": [
        {"id": 99, "key": "I2024-HOMBRE-SALE", "name": "İNDİRİM"}]},
]}


def test_zara_picks_sale_categories_in_women_only():
    ids, sale, labels = zara.pick_categories(ZARA_CATS)
    assert sale and ids == [20, 21]
    assert labels[21] == "KABAN ÖZEL FİYATLAR KOLEKSİYON"


def test_zara_falls_back_to_view_all():
    cats = {"categories": [dict(ZARA_CATS["categories"][0])]}
    cats["categories"][0]["subcategories"] = [ZARA_CATS["categories"][0]["subcategories"][0]]
    cats["categories"][0]["subcategories"][0] = dict(cats["categories"][0]["subcategories"][0])
    cats["categories"][0]["subcategories"][0]["subcategories"] = [
        ZARA_CATS["categories"][0]["subcategories"][0]["subcategories"][0]]
    ids, sale, _ = zara.pick_categories(cats)
    assert not sale and ids == [12]


def _zara_product(pid, price, old=None, section="WOMAN"):
    color = {"id": "800", "price": price, "xmedia": [{"type": "image",
             "url": "https://static.zara.net/assets/public/x/04772276620-a4.jpg?ts=1&w={width}"}]}
    if old:
        color["oldPrice"] = old
    return {"id": pid, "type": "Product", "name": "PİLE KOLLU MİNİ ELBİSE", "price": price,
            "sectionName": section, "detail": {"colors": [color]},
            "seo": {"keyword": "pile-kollu-mini-elbise", "seoProductId": "07827777", "discernProductId": pid}}


def test_zara_parse_only_discounted_women():
    data = {"productGroups": [{"elements": [{"commercialComponents": [
        _zara_product(1, 129000, 259000),
        _zara_product(2, 259000),
        _zara_product(3, 99000, 199000, section="MAN"),
        {"type": "Bundle", "id": 4},
    ]}]}]}
    items = list(zara.parse_products(data, "KABAN ÖZEL FİYATLAR"))
    assert len(items) == 1
    assert items[0].category == "Elbise" and items[0].sizes is None
    p = items[0]
    assert (p.price, p.old_price, p.discount) == (1290.0, 2590.0, 50)
    assert p.url == "https://www.zara.com/tr/tr/pile-kollu-mini-elbise-p07827777.html?v1=1"
    assert p.image.endswith("w=563") and p.name == "Pile kollu mini elbise"


ITX_TREE = {"categories": [
    {"id": 100, "name": "Kadın", "subcategories": [
        {"id": 110, "name": "Giyim", "subcategories": [
            {"id": 111, "name": "Elbise", "subcategories": []},
            {"id": 112, "name": "Jean", "subcategories": []}]},
        {"id": 120, "name": "%50'ye varan İNDİRİM", "subcategories": [
            {"id": 121, "name": "Mont", "subcategories": [], "viewCategoryId": 1210}]},
    ]},
    {"id": 200, "name": "Erkek", "subcategories": [{"id": 201, "name": "İndirim", "subcategories": []}]},
]}


def test_inditex_categories():
    ids, sale, labels = inditex.pick_categories(ITX_TREE)
    assert sale and ids == [120, 1210]
    assert labels[1210] == "Mont %50'ye varan İNDİRİM"
    tree = {"categories": [{"id": 100, "name": "Kadın", "subcategories": ITX_TREE["categories"][0]["subcategories"][:1]}]}
    ids, sale, _ = inditex.pick_categories(tree)
    assert not sale and ids == [111, 112]


def test_inditex_parse_products():
    data = {"products": [
        {"id": 5001, "name": "Suni deri ceket", "bundleProductSummaries": [{
            "productUrl": "suni-deri-ceket-c0p5001.html", "sectionName": "WOMEN",
            "detail": {"colors": [{"sizes": [
                {"name": "XS", "price": "129900", "oldPrice": "259900", "visibilityValue": "SHOW"},
                {"name": "S", "price": "129900", "oldPrice": "259900", "visibilityValue": "NOT_AVAILABLE"},
                {"name": "M", "price": "129900", "oldPrice": "259900", "isBuyable": True}],
                                   "image": {"url": "https://static.bershka.net/assets/public/a/b.jpg?w={width}"}}]}}]},
        {"id": 5002, "name": "Basic tişört", "bundleProductSummaries": [{
            "detail": {"colors": [{"sizes": [{"price": "39900"}]}]}}]},
        {"id": 5003, "name": "Erkek jean", "bundleProductSummaries": [{
            "sectionName": "MAN", "detail": {"colors": [{"sizes": [{"price": "50000", "oldPrice": "90000"}]}]}}]},
    ]}
    items = list(inditex.parse_products(data, "bershka", {"5001": "Mont İNDİRİM"}))
    assert [p.id for p in items] == ["bershka-5001"]
    p = items[0]
    assert (p.price, p.old_price, p.discount) == (1299.0, 2599.0, 50)
    assert p.url == "https://www.bershka.com/tr/suni-deri-ceket-c0p5001.html"
    assert p.image == "https://static.bershka.net/assets/public/a/b.jpg?w=600"
    assert p.category == "Dış giyim" and p.sizes == ["XS", "M"]


def test_categorize():
    from scraper.common import categorize
    assert categorize("Topuklu çizme") == "Ayakkabı"
    assert categorize("Jean ceket") == "Dış giyim"
    assert categorize("Triko pantolon") == "Alt"
    assert categorize("Işıltılı mini", "DRESS") == "Elbise"
    assert categorize("Kare tokalı kemer") == "Aksesuar"
    assert categorize("xyz") == "Diğer"
