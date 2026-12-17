# Claude Code için

Önce `NOTES.md` dosyasını oku. Durum ve sıradaki işler orada yazıyor. Oturum bitince NOTES.md'yi güncelle.

## İlk kurulum (kullanıcı "kur", "GitHub'a yükle" ya da "yayınla" derse)

Adımları sırayla uygula. Her adımdan önce o işin zaten yapılıp yapılmadığına bak, yapıldıysa atla.

1. **GitHub CLI kurulu mu?** `gh --version`
   Kurulu değilse işletim sistemine göre kur:
   - Windows: `winget install --id GitHub.cli -e` (winget yoksa: `choco install gh` ya da `scoop install gh`)
   - macOS: `brew install gh` (Homebrew yoksa önce kullanıcıya sor)
   - Debian/Ubuntu: https://github.com/cli/cli/blob/trunk/docs/install_linux.md adresindeki resmi apt deposu adımları
   - Diğer Linux: aynı sayfadaki ilgili paket yöneticisi
   Kurulumdan sonra terminalin PATH'i yenilenmemiş olabilir. `gh --version` yine çalışmazsa terminali yeniden açmasını söyle.
2. **Giriş yapılmış mı?** `gh auth status`
   Giriş yoksa `gh auth login --web --git-protocol https` komutunu çalıştır. Ekranda çıkan kodu kullanıcıya göster, tarayıcıda onaylamasını bekle. Şifreyi ya da token'ı kullanıcıdan isteme, girişi kendisi yapsın.
3. **git hazır mı?** `git --version`. Kurulu değilse 1. adımdaki gibi kur (winget: `Git.Git`, brew: `git`).
   `git config user.name` boşsa kullanıcıya hangi ad ve e-postayı kullanacağını sor.
4. **Repo oluştur ve yükle** (repo adı için kullanıcıya sor, varsayılan `indirim-takip`):
   ```bash
   git init -b main
   git add . && git commit -m "ilk sürüm"
   gh repo create indirim-takip --public --source=. --remote=origin --push
   ```
   Repo **public** olmalı. Private repoda Pages ücretli ve Actions dakikaları sınırlı.
5. **Actions'a yazma izni** (tarama sonucu `docs/data.json` dosyasını commit'leyebilsin):
   ```bash
   gh api -X PUT repos/{owner}/{repo}/actions/permissions/workflow -f default_workflow_permissions=write
   ```
6. **GitHub Pages'i aç** (main dalı, /docs klasörü):
   ```bash
   gh api -X POST repos/{owner}/{repo}/pages -f "source[branch]=main" -f "source[path]=/docs"
   ```
   409 dönerse Pages zaten açıktır, sorun yok.
7. **İlk taramayı başlat ve izle:**
   ```bash
   gh workflow run update.yml
   gh run watch "$(gh run list --workflow=update.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
   ```
8. **Sonucu kullanıcıya bildir:**
   - Sayfa adresi: `gh api repos/{owner}/{repo}/pages --jq .html_url` (ilk yayın 1-2 dakika sürebilir)
   - Log'daki marka satırları ("X indirimli ürün" / "HATA: ...")
   - Hata varsa: `gh run download <id> -n debug` ile debug çıktısını indir ve NOTES.md'deki "İlk GitHub çalıştırmasından sonra yapılacaklar" adımlarını uygula.
9. NOTES.md'ye repo adını, sayfa adresini ve ilk çalıştırmanın sonucunu yaz.

`{owner}/{repo}` yerine gerçek değerleri koy: `gh repo view --json nameWithOwner --jq .nameWithOwner`
