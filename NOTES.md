# İlerleme notları

Yeni oturumda önce bu dosyayı oku; projeyi baştan taramaya gerek yok. Her oturum sonunda güncelle.

## Hedef
Kız arkadaşım için: Zara, Bershka, Pull&Bear, Stradivarius → yalnızca **kadın** kategorisi,
yalnızca **indirimli** ürünler. Tek sayfada resim + isim + eski/yeni fiyat + link. Yarım saatlik güncelleme (17.12.2026'da saatlikten değişti),
tamamen ücretsiz (public repo + GitHub Actions + GitHub Pages).

## Durum (16.12.2026)
| Marka | Durum |
|---|---|
| Zara | API yapısı tarayıcıdan **doğrulandı** (`/categories?ajax=true`, `/category/{id}/products?ajax=true`). Fiyatlar kuruş (559000 = 5.590 TL). İndirimli üründe `oldPrice` bekleniyor. İndirim alanı henüz canlıda görülmedi. |
| Bershka, Pull&Bear, Stradivarius | Siteler normal tarayıcıda açılıyor (bot ekranı yok). `itxrest` uç noktaları ve alan adları **bilinen yapıya göre yazıldı, canlı doğrulanmadı.** |

Not: 16.12.2026 itibarıyla Inditex'te sezon indirimi başlamamıştı. Zara kadın menüsünde yalnızca "ÖZEL FİYATLAR"
vardı. Kod indirim bölümü yoksa tüm kadın kategorilerini tarayıp `oldPrice > price` olanları alıyor.

## Yayın (17.12.2026)
- Repo: https://github.com/akifyavuz41/indirimtakip (public), sayfa: https://akifyavuz41.github.io/indirimtakip/
- Actions yazma izni ve Pages (main /docs) açıldı. Commit kimliği: repo-yerel noreply adresi.
- **İlk çalıştırma (run 50009296433) başarısız:** 4 marka da GitHub Actions IP'sinden Akamai "Access Denied" aldı
  (Zara: HTTP 403 /categories; diğerleri: sayfa Access Denied → "Mağaza bilgisi alınamadı"). Kod hatası değil, veri merkezi IP engeli.
  Bot korumasını aşmaya çalışmıyoruz. Seçenek: taramayı kullanıcının bilgisayarında (ev IP'si) çalıştırıp data.json'u push'lamak.
- **Workflow kullanıcının isteğiyle duraklatıldı (disabled_manually).** Kullanıcı bilgisayarı her gün açamayabilir,
  yerel tarama şimdilik istenmedi; "sonra konuşuruz". Tekrar açmak: `gh workflow enable update.yml`.
- gh yolu: `C:\Program Files\GitHub CLI\gh.exe` (PATH'e yeni terminalde gelir).

## İlk GitHub çalıştırmasından sonra yapılacaklar
1. Actions → son çalıştırma → log: her marka için "X indirimli ürün" veya "HATA: ..." satırı.
2. Artifacts → `debug` indir: `debug/<marka>/01.json...` ham yanıtlar, hata varsa `hata.png`/`hata.html`.
3. Inditex markalarında kontrol et:
   - `store=… catalog=… lang=…` log'a düştü mü? (Düşmediyse `start` adresini değiştir.)
   - Kategori ağacı uç noktası (`/itxrest/2/.../category`) ve ürün listesi (`/itxrest/3/.../category/{id}/product`) 200 dönüyor mu?
   - `productsArray` yanıtında fiyat alanları `price`/`oldPrice` mi? Resim URL'si nerede? `_prices` ve `_image` buna göre düzeltilmeli.
   - Ürün linki (`productUrl` veya `-c0p{id}.html`) doğru sayfayı açıyor mu?
4. Zara'da indirimli ürün çıktığında `oldPrice` alanını doğrula.
5. Bir site HTTP 403 / JSON yerine HTML dönüyorsa: bot koruması demektir, aşmaya çalışma, markayı `DISABLED`'a al.

Mango kullanıcının isteğiyle listeden çıkarıldı (16.12.2026). Sitesi bot doğrulama ekranı gösteriyordu.

## Dosyalar
- `CLAUDE.md` ilk kurulum adımları (gh kurulumu dahil)
- `scraper/main.py` orkestrasyon, `docs/data.json` yazar (first_seen korunur, hatalı markada eski veri kalır)
- `scraper/zara.py`, `scraper/inditex.py` marka ayrıştırıcıları; `scraper/common.py` yardımcılar
- `docs/index.html` tek dosyalık sayfa (marka filtresi, arama, sıralama, YENİ rozeti; üstte "son güncelleme X dk önce · sonraki ~Y dk sonra"; açıkken 5 dk.da bir sessizce yeni veri kontrolü, elle yenileme yok)
- `.github/workflows/update.yml` yarım saatte bir (`17,47 * * * *`) + elle çalıştırma; sayfadaki "sonraki güncelleme" hesabı (`nextUpdate` in index.html) bu dakikalara göre (~:23 ve ~:53)
- `tests/test_parsers.py` örnek JSON ile ayrıştırıcı testleri (7/7 geçiyor)

## Kategori/beden verisi ve filtre (17.12.2026)
- Her ürüne `category` (Elbise, Dış giyim, Alt, Üst, Triko, Ayakkabı, Çanta, İç giyim, Aksesuar, Diğer) ve
  `sizes` (stokta olan bedenler; `null` = bilgi yok) eklendi. Kategori `common.categorize()` ile ürün adı > ürün ailesi > site kategorisi
  sırasıyla anahtar kelimeden tahmin ediliyor.
- Zara: liste API'si beden vermiyor → `sizes: null`. Beden almak her ürün için ayrı istek demek (yüzlerce/saat) → yapılmadı.
- Inditex: bedenler `productsArray` içindeki `sizes[]` (`name`, `visibilityValue`/`isBuyable`) alanından okunuyor — **canlı doğrulanmadı.**
  İlk çalıştırmada debug çıktısında beden alanlarını kontrol et; `UNAVAILABLE` kümesini gerçek değerlere göre güncelle.
- **Sayfadaki filtre arayüzü kullanıcının isteğiyle kaldırıldı (17.12.2026), sonra tekrar eklenebilir.** Veri tarafı (`category`, `sizes`)
  duruyor, data.json'a yazılmaya devam ediyor. Kaldırılan arayüz: "Filtre" butonu + alttan açılan panel, kategori/beden çoklu seçim,
  beden seçiliyken bedeni bilinmeyen (Zara) ürünler gizlenir notu.

## Fikirler (yapılmadı)
- Yeni indirim çıkınca Telegram bildirimi (ücretsiz bot).
- Zara için beden: yalnızca indirimli ürünlerin stok bilgisini ayrı istekle almak (istek sayısına dikkat).
