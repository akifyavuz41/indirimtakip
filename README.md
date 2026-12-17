# İndirim Takip

Zara, Bershka, Pull&Bear ve Stradivarius'un Türkiye sitelerinde **kadın** bölümündeki indirimli
ürünleri yarım saatte bir tarar. Hepsini tek bir sayfada resim, isim, eski ve yeni fiyat ve ürün linkiyle gösterir.
Ücretsizdir: tarama GitHub Actions'ta, sayfa GitHub Pages'te çalışır. Bunun için repo **public** olmalı.

## Kurulum (bir kez, ~10 dakika)

**Kolay yol:** Klasörde Claude Code'u aç ve "kur" yaz. `CLAUDE.md` dosyasındaki adımları uygular: GitHub CLI yoksa kurar, GitHub girişini başlatır, repoyu açar, Pages'i ve izinleri ayarlar, ilk taramayı çalıştırır.

**Elle:**


1. GitHub'da yeni bir **public** repo aç (ör. `indirim-takip`) ve bu klasörün içeriğini yükle:
   ```bash
   git init && git add . && git commit -m "ilk sürüm"
   git branch -M main
   git remote add origin https://github.com/KULLANICI/indirim-takip.git
   git push -u origin main
   ```
2. Repo → **Settings → Pages** → *Build and deployment*: Source = **Deploy from a branch**,
   Branch = **main**, klasör = **/docs** → Save.
3. Repo → **Settings → Actions → General** → *Workflow permissions*: **Read and write permissions** → Save.
4. Repo → **Actions** sekmesi → "İndirimleri güncelle" → **Run workflow** ile ilk taramayı başlat.
5. Birkaç dakika sonra sayfa `https://KULLANICI.github.io/indirim-takip/` adresinde açılır.
   Telefonda Safari/Chrome'dan **Ana ekrana ekle** dersen uygulama gibi açılır.

Sonrasında tarama yarım saatte bir (her saatin 17. ve 47. dakikasında) kendiliğinden çalışır. GitHub zamanlanmış işleri birkaç
dakika, yoğun saatlerde biraz daha geç başlatabilir.

## Nasıl çalışır

- `scraper/` gerçek bir tarayıcıyla (Playwright + Chromium) siteye girer ve sitenin kendi
  ürün API'sinden veriyi okur.
- Markada bir **indirim / özel fiyatlar** bölümü varsa yalnızca orayı tarar. Yoksa bütün kadın
  kategorilerine bakar ve eski fiyatı yeni fiyatından yüksek olan ürünleri alır.
- Sonuç `docs/data.json` dosyasına yazılır ve commit'lenir. `docs/index.html` bu dosyayı okur.
- Bir marka o turda taranamazsa son başarılı verisi kalır, sayfada küçük bir uyarı çıkar.
- Bot koruması olan siteler zorlanmaz.

## Yerelde çalıştırma

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q                       # ayrıştırıcı testleri
python -m scraper.main --brand zara --debug
cd docs && python -m http.server 8000     # http://localhost:8000
```

`--debug` ham API yanıtlarını `debug/<marka>/` klasörüne yazar. Hata olursa ekran görüntüsünü de oraya kaydeder.
GitHub'da aynı çıktı her çalıştırmanın **Artifacts** bölümünde "debug" adıyla 3 gün durur.
