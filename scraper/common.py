"""Ortak yardımcılar: ürün modeli, fiyat çevirme, kategori adı eşleştirme."""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict


class ScrapeError(Exception):
    """Bir markada beklenen veri alınamadığında fırlatılır (mesaj sayfada gösterilir)."""


@dataclass
class Product:
    id: str
    brand: str
    name: str
    url: str
    image: str | None
    price: float
    old_price: float
    category: str = "Diğer"
    sizes: list[str] | None = None  # stokta olan bedenler; None = site beden bilgisi vermiyor

    @property
    def discount(self) -> int:
        if not self.old_price:
            return 0
        return round((1 - self.price / self.old_price) * 100)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["discount"] = self.discount
        return d


_TR = str.maketrans({"ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c", "â": "a", "î": "i"})


def norm(text: str | None) -> str:
    """Türkçe büyük/küçük harf ve aksanları sadeleştirir: 'ÖZEL FİYATLAR' -> 'ozel fiyatlar'."""
    s = (text or "").replace("İ", "i").replace("I", "ı").lower()
    return s.translate(_TR)


SALE_HINTS = [
    "indirim", "sale", "ozel fiyat", "firsat", "rebaja", "special price",
    "precios especiales", "last chance", "son kalan", "outlet", "%",
]
WOMAN_HINTS = {"kadin", "woman", "women", "mujer"}
EXCLUDE_TOKENS = {
    "erkek", "man", "men", "hombre", "cocuk", "kids", "kid", "nino", "nina",
    "bebek", "baby", "home", "teen", "personalized", "perso",
}


def tokens(text: str | None) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", norm(text)) if t}


def is_sale(text: str | None) -> bool:
    n = norm(text)
    return any(h in n for h in SALE_HINTS)


def is_woman(text: str | None) -> bool:
    return bool(tokens(text) & WOMAN_HINTS)


def is_excluded(text: str | None) -> bool:
    return bool(tokens(text) & EXCLUDE_TOKENS)


def cents(value) -> float | None:
    """Inditex fiyatları kuruş cinsinden gelir: 129900 veya "129900" -> 1299.0."""
    if value is None or value == "":
        return None
    try:
        s = str(value).strip()
        if "." in s or "," in s:  # zaten TL cinsinden ondalıklı yazılmış
            return float(s.replace(",", "."))
        return int(s) / 100
    except (TypeError, ValueError):
        return None


def walk(obj):
    """JSON ağacındaki bütün dict'leri sırayla verir."""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(text)).strip("-") or "urun"


def tr_capitalize(text: str | None) -> str:
    """Türkçe kurallarla 'PİLE KOLLU ELBİSE' -> 'Pile kollu elbise'."""
    s = (text or "").strip().replace("İ", "i").replace("I", "ı").lower()
    if not s:
        return s
    first = {"i": "İ", "ı": "I"}.get(s[0], s[0].upper())
    return first + s[1:]


# --- Kategori ve beden -------------------------------------------------------
# Sıra önemli: ilk eşleşen kazanır ("kemerli elbise" -> Elbise, "jean ceket" -> Dış giyim).
CATEGORIES = [
    ("Ayakkabı", ["ayakkabi", "bot", "botin", "cizme", "sneaker", "sandalet", "terlik", "topuklu",
                  "babet", "loafer", "mokasen", "shoe", "boot", "sandal", "heel", "spor ayakkabi"]),
    ("Çanta", ["canta", "bag", "clutch", "cuzdan"]),
    ("İç giyim", ["ic giyim", "sutyen", "bralet", "pijama", "mayo", "bikini", "lingerie", "kulot"]),
    ("Elbise", ["elbise", "tulum", "dress", "jumpsuit"]),
    ("Dış giyim", ["kaban", "mont", "ceket", "blazer", "trenckot", "trench", "parka", "yelek", "palto",
                   "coat", "jacket", "puffer", "anorak", "kurk", "overshirt", "outerwear"]),
    ("Alt", ["pantolon", "jean", "kot", "etek", "sort", "tayt", "esofman", "jogger", "trouser", "pant",
             "skirt", "short", "denim", "legging"]),
    ("Triko", ["triko", "kazak", "hirka", "knit", "knitwear", "sweater", "cardigan", "orgu"]),
    ("Üst", ["gomlek", "bluz", "tisort", "shirt", "top", "body", "sweatshirt", "crop", "atlet", "polo",
             "bustiyer", "korse", "tunik", "hoodie", "kapusonlu", "blouse"]),
    ("Aksesuar", ["aksesuar", "taki", "kolye", "kupe", "bileklik", "yuzuk", "kemer", "sapka", "bere",
                  "atki", "sal", "eldiven", "gozluk", "corap", "toka", "fular", "accessor", "jewel",
                  "parfum", "makyaj"]),
]
_SUFFIX = r"(?:|lar|ler|lari|leri|li|lu|si|su|i|u|lik|luk|s|es)"
_CAT_RE = [(label, re.compile(r"\b(?:" + "|".join(re.escape(k) for k in kws) + r")" + _SUFFIX + r"\b"))
           for label, kws in CATEGORIES]


def categorize(*texts: str | None) -> str:
    """Ürün adı, ardından kategori adı, ardından ürün ailesi sırasıyla bakılır."""
    for text in texts:
        n = " ".join(re.split(r"[^a-z0-9]+", norm(text)))
        if not n.strip():
            continue
        for label, rx in _CAT_RE:
            if rx.search(n):
                return label
    return "Diğer"


def clean_size(name) -> str | None:
    s = str(name or "").strip().upper()
    return s or None
