# Dolapta Ne Var? — Faz Planı

Nasıl kullanılır:
1. Boş bir proje klasörü aç, `CLAUDE.md` ve `PLAN.md` dosyalarını içine koy, klasörü VS Code'da aç.
2. Claude sohbet panelinde sırayla her fazın **Prompt** bölümünü kopyalayıp yapıştır.
3. Claude bitirince **Bitti sayılır** listesini kendin kontrol et. Hepsi tamamsa commit at ve sonraki faza geç.
4. Bir hata çıkarsa hatanın tam metnini Claude'a yapıştır: "Bu hatayı düzelt, başka bir şeye dokunma."

---

## Faz 0 — Kurulum

**Prompt:**
```
CLAUDE.md ve PLAN.md dosyalarını oku. Faz 0'ı yap:
- Bu klasörde Python sanal ortamı (venv) için gereken komutları bana Windows ve Mac için ayrı ayrı ver; ben çalıştıracağım.
- requirements.txt oluştur: django, opencv-python, google-genai, python-dotenv.
- Django projesi "mutfak" ve uygulama "dolap" oluştur (proje kökü bu klasör olacak, yani `django-admin startproject mutfak .`).
- "dolap" uygulamasını INSTALLED_APPS'e ekle. LANGUAGE_CODE = "tr", TIME_ZONE = "Europe/Istanbul" yap.
- settings.py başında python-dotenv ile .env dosyasını yükle.
- .gitignore (venv/, db.sqlite3, .env, __pycache__/, media/, *.pyc) ve .env.example (GEMINI_API_KEY=, GEMINI_MODEL=) dosyalarını oluştur.
- dolap/moduller/ klasörünü boş __init__.py ile oluştur.
- Basit bir ana sayfa yap: base.html şablonu (üst menü: Stok, Fotoğraftan Ekle, Tarifler — şimdilik linkler boş olabilir), static/dolap/style.css, ve "Dolapta Ne Var?" başlıklı karşılama sayfası.
- migrate çalıştır. Bitince CLAUDE.md'deki "Çalışma şekli" kurallarına göre özet ver.
```

**Bitti sayılır:**
- [ ] `python manage.py runserver` sonrası `http://127.0.0.1:8000` adresinde Türkçe karşılama sayfası açılıyor
- [ ] Üst menü görünüyor
- [ ] `dolap` uygulaması `INSTALLED_APPS` içinde
- [ ] `.gitignore` içinde `venv/`, `db.sqlite3`, `.env` var
- [ ] `requirements.txt` ve `.env.example` var
- [ ] GitHub'da depo açıldı ve ilk push yapıldı (`git init`, `git add .`, `git commit -m "Faz 0: kurulum"`)

---

## Faz 1 — Stok yönetimi

**Prompt:**
```
CLAUDE.md'yi tekrar oku. Faz 1'i yap: stok yönetimi.
- models.py: CLAUDE.md'deki Malzeme ve StokKalemi modellerini yaz (Tarif modellerini henüz yazma). Malzeme adını kaydederken küçük harfe ve boşluksuz hale getir.
- dolap/moduller/birimler.py: gram_cinsinden(malzeme, miktar, birim) fonksiyonu (adet ise miktar * malzeme.adet_gram, gram ise aynen) ve miktar_yazisi(miktar, birim) fonksiyonu (örn. "2 adet", "150 g").
- dolap/moduller/stok.py: stoga_ekle(malzeme_adi, miktar, birim), stok_listesi(), stok_guncelle(...), stok_sil(...). Aynı malzeme zaten stoktaysa yeni kayıt açma, miktarı topla (birim farklıysa birimler.py ile stoğun birimine çevir). Bilinmeyen bir malzeme adı girilirse yeni Malzeme oluştur (adet_gram ve kalori_100g boş/0 kalabilir, sonra düzenlenir).
- Sayfalar: stok listesi (tablo: malzeme, miktar, birim, Düzenle, Sil), elle ekleme formu (ad, miktar, birim seçimi adet/gram), düzenleme formu, silme onayı. Sil işlemi POST ile olsun.
- Malzeme ve StokKalemi'ni admin'e kaydet.
- fixtures/demo.json: en az şu malzemeler: soğan (adet, 110 g), domates (adet, 120 g), yumurta (adet, 50 g), biber (adet, 30 g), patates (adet, 170 g), salatalık (adet, 200 g), peynir (gram), makarna (gram), pirinç (gram), un (gram), süt (gram, 1 ml ≈ 1 g varsay), tereyağı (gram), zeytinyağı (gram). Kalori alanını şimdilik 0 bırakabilirsin, Faz 2'de dolduracağız. Birkaç örnek stok kaydı ekle (örn. 3 domates, 2 soğan, 2 yumurta, 200 g peynir).
- tests.py: birimler.py ve stok.py için testler: elle ekleme, aynı malzemeyi tekrar ekleyince miktarın toplanması, adet-gram dönüşümü, düzenleme, silme.
- makemigrations, migrate, loaddata demo, test çalıştır. Özet ver.
```

**Bitti sayılır:**
- [ ] `python manage.py loaddata demo` sonrası stok sayfasında demo malzemeler görünüyor
- [ ] Elle "1 adet soğan" ekleyince soğan miktarı artıyor (yeni satır açılmıyor)
- [ ] Gram cinsinden ekleme çalışıyor (örn. 250 g makarna)
- [ ] Düzenle ve Sil düğmeleri çalışıyor
- [ ] `python manage.py test` geçiyor
- [ ] Commit: `Faz 1: stok yönetimi`

---

## Faz 2 — Kalori tahmini

**Prompt:**
```
CLAUDE.md'yi tekrar oku. Faz 2'yi yap: kalori tahmini.
- fixtures/demo.json içindeki her malzemeye kalori_100g değerini yaz. Değerler için USDA FoodData Central (https://fdc.nal.usda.gov) çiğ/ham ürün değerlerini kullan; ortalama yuvarlanmış değerler yeterli. Hangi değeri kullandığını docs/besin_kaynaklari.md dosyasına tablo olarak yaz (malzeme, kcal/100 g, ortalama 1 adet gramı, kaynak).
- dolap/moduller/kalori.py: tahmini_kalori(malzeme, miktar, birim) fonksiyonu. Önce birimler.gram_cinsinden ile grama çevir, sonra gram * kalori_100g / 100. Sonucu tam sayıya yuvarla. Kalori verisi 0 veya boşsa None döndür, ekranda "veri yok" yazsın.
- Stok listesine "Tahmini kcal" sütunu ve en altta toplam tahmini kcal ekle. Başlıkta "tahmini" kelimesi mutlaka geçsin.
- Düzenleme ekranında malzemenin adet gramı ve 100 g kalorisi de düzeltilebilsin (kullanıcı miktarı ve dönüşümü düzeltebilsin).
- Kalori için testler: gram girişinde hesap, adet girişinde ortalama gramajla hesap, veri yoksa None.
- Testleri çalıştır, özet ver.
```

**Bitti sayılır:**
- [ ] Stok listesinde her satırda "Tahmini kcal" görünüyor (örn. 2 yumurta ≈ 143 kcal)
- [ ] Miktarı değiştirince kcal değişiyor
- [ ] `docs/besin_kaynaklari.md` var ve kaynak belirtilmiş
- [ ] Testler geçiyor
- [ ] Commit: `Faz 2: kalori tahmini`

---

## Faz 3 — Tarif önerisi

**Prompt:**
```
CLAUDE.md'yi tekrar oku. Faz 3'ü yap: tarif önerisi.
- models.py: Tarif ve TarifMalzemesi modellerini ekle, admin'e kaydet.
- fixtures/demo.json'a en az 6 tarif ekle, malzeme miktarları belli olsun. Örnekler:
  * Menemen: 2 adet yumurta, 2 adet domates, 1 adet biber, 1 adet soğan (isteğe bağlı değil, basit tut), 10 g zeytinyağı
  * Omlet: 3 adet yumurta, 50 g peynir, 10 g tereyağı
  * Çoban salata: 2 adet domates, 1 adet salatalık, 1 adet soğan, 1 adet biber, 15 g zeytinyağı
  * Peynirli makarna: 200 g makarna, 80 g peynir, 15 g tereyağı
  * Patates kızartması / fırın patates: 3 adet patates, 20 g zeytinyağı
  * Sade pilav: 200 g pirinç, 20 g tereyağı
  Her tarifin kısa yapılışı olsun.
- dolap/moduller/tarif_eslestirme.py:
  * eksikleri_bul(tarif, stok_sozlugu) -> eksik listesi. Her eksik için: malzeme adı, gereken miktar, stoktaki miktar, eksik miktar, birim. Karşılaştırmayı birimler.gram_cinsinden ile gram üzerinden yap, ama eksik miktarı kullanıcıya tarifteki birimle göster (adet ise yukarı yuvarla: 1.2 adet eksikse "2 adet").
  * tarifleri_sirala(tarifler, stok) -> önce yapılabilenler (eksik yok), sonra eksiği az olanlar.
  * oneri_cumlesi(tarif, eksikler) -> "2 adet yumurta alırsan Menemen yapabilirsin." gibi tek cümle; birden fazla eksik varsa "2 adet yumurta ve 50 g peynir alırsan Omlet yapabilirsin."
- Tarifler sayfası: üstte "Şimdi yapabileceklerin" (yeşil kartlar), altta "Biraz alışverişle yapabileceklerin" (her kartta öneri cümlesi ve eksik listesi). Karta tıklayınca tarif detayı (malzemeler, stokta var/yok işareti, yapılış).
- Testler: tüm malzeme varken yapılabilir sayılması, eksik miktarın doğru hesabı (gram ve adet), adet-gram karışık karşılaştırma, sıralama, öneri cümlesi.
- loaddata, test, özet.
```

**Bitti sayılır:**
- [ ] Tarifler sayfasında yapılabilenler üstte
- [ ] Yumurtayı stoktan silince Menemen alta iniyor ve "2 adet yumurta alırsan Menemen yapabilirsin." yazıyor
- [ ] Eksik miktarlar doğru (stokta 1 yumurta varken Menemen için "1 adet yumurta" eksik)
- [ ] Testler geçiyor
- [ ] Commit: `Faz 3: tarif önerisi`

---

## Faz 4 — "Yemeği yaptım" ve stoktan düşme

**Prompt:**
```
CLAUDE.md'yi tekrar oku. Faz 4'ü yap: Yemeği yaptım.
- stok.py'ye tariften_dus(tarif) fonksiyonu ekle:
  1. Önce tarif_eslestirme.eksikleri_bul ile kontrol et.
  2. Eksik varsa HİÇBİR şeyi değiştirme, (False, eksikler) döndür.
  3. Eksik yoksa transaction.atomic() içinde her malzemeyi stoktan düş. Tarif birimi ile stok birimi farklıysa birimler.py ile stoğun birimine çevirerek düş. Miktar 0'a inerse stok kaydını sil. (True, []) döndür.
- Tarif detay sayfasına "Yemeği yaptım" düğmesi (POST) ekle. Başarılıysa "Afiyet olsun! Stok güncellendi." mesajı ve stok sayfasına yönlendir. Başarısızsa eksik malzemeleri kırmızı listede göster ve stok değişmesin.
- Testler: başarılı düşme sonrası miktarların tam doğru olması (örn. 3 domates - 2 = 1), adet tarif / gram stok durumunda doğru düşme, 0'a inen kaydın silinmesi, eksik varken HİÇBİR stok kaydının değişmemesi.
- Test çalıştır, özet ver.
```

**Bitti sayılır:**
- [ ] Menemen yapılabilirken "Yemeği yaptım" deyince yumurta, domates, biber, soğan, zeytinyağı doğru miktarda azalıyor
- [ ] Bir malzeme eksikken düğmeye basınca eksik gösteriliyor ve stok hiç değişmiyor
- [ ] Testler geçiyor
- [ ] Commit: `Faz 4: yemeği yaptım`

---

## Faz 5 — Fotoğraftan ekleme (OpenCV + Gemini)

Önce: https://aistudio.google.com adresinden ücretsiz API anahtarı al, proje kökünde `.env` dosyası oluştur ve içine `GEMINI_API_KEY=anahtarın` yaz. `.env` dosyasını asla commit etme.

**Prompt:**
```
CLAUDE.md'yi tekrar oku. Faz 5'i yap: fotoğraftan ekleme.
- dolap/moduller/goruntu_isleme.py:
  * fotografi_hazirla(dosya_baytlari) -> OpenCV ile baytları oku (cv2.imdecode), okunamazsa anlaşılır bir hata ver. Uzun kenarı en fazla 1024 piksel olacak şekilde oranı koruyarak küçült (cv2.resize). JPEG baytlarına çevir (cv2.imencode) ve döndür. Sunumda anlatılacak, her adımı yorumla.
- dolap/moduller/tanima_api.py:
  * google-genai paketiyle Gemini'ye fotoğraf + Türkçe prompt gönder. Anahtarı os.environ["GEMINI_API_KEY"]'den, model adını GEMINI_MODEL'den oku; yoksa varsayılan model kullan. Varsayılan modeli yazmadan önce https://ai.google.dev/gemini-api/docs/models adresinden güncel, ücretsiz katmanda görsel destekleyen bir flash modeli seç ve hangi modeli seçtiğini bana söyle.
  * Modelden JSON iste (response_mime_type="application/json" ve şema): [{"ad": "soğan", "miktar": 1, "birim": "adet"}, ...]. Prompt'ta: sadece yiyecek malzemelerini say, adları Türkçe ve tekil yaz, sayılabilenleri "adet", diğerlerini tahmini "gram" ver.
  * malzemeleri_tani(jpeg_baytlari) -> liste döndürür. Anahtar yoksa, ağ/servis hatası olursa veya cevap JSON değilse uygulamayı çökertme; özel bir TanimaHatasi fırlat ve Türkçe mesaj ver ("Görüntü tanıma şu an kullanılamıyor, malzemeleri elle ekleyebilirsin.").
  * JSON ayrıştırma işini ayrı bir fonksiyona koy (cevabi_ayristir(metin)) ki API olmadan test edilebilsin.
- Sayfa akışı:
  1. "Fotoğraftan Ekle" sayfası: dosya yükleme formu.
  2. Yükleyince: goruntu_isleme -> tanima_api. Sonuçlar DÜZENLENEBİLİR bir tabloda gelir (her satır: ad, miktar, birim seçimi, "Ekleme" kutusu). Kullanıcı satır ekleyebilsin (birkaç boş satır yeterli; Django formset kullanabilirsin ama basit tut).
  3. Henüz HİÇBİR ŞEY stoğa kaydedilmez. Kullanıcı "Onayla ve stoğa ekle" deyince stok.stoga_ekle ile kaydedilir.
  4. Hata olursa mesaj gösterilir ve elle ekleme sayfasına link verilir.
  Yüklenen fotoğrafı diske kaydetmek zorunda değilsin; önizleme için küçültülmüş hali base64 ile sayfada gösterilebilir.
- Testler (gerçek API'yi ÇAĞIRMADAN):
  * goruntu_isleme: numpy ile oluşturulmuş 3000x2000 sahte görüntü 1024 uzun kenara iniyor mu, bozuk bayt hata veriyor mu.
  * cevabi_ayristir: geçerli JSON, bozuk JSON.
  * Onay akışı: tanima_api.malzemeleri_tani'yi unittest.mock.patch ile sahte sonuç döndürecek şekilde değiştir; yükleme sonrası stok DEĞİŞMEMELİ, onay POST'undan sonra stok artmalı.
  * Anahtar yokken sayfanın hata mesajıyla açılması ve elle eklemenin çalışması.
- Test çalıştır. Sonra bana gerçek API ile denemem için adımları ver. Özette hangi kısmın sahte (mock) testle, hangi kısmın gerçek servisle doğrulanması gerektiğini AYRI AYRI yaz.
```

**Bitti sayılır:**
- [ ] Gerçek bir tezgâh fotoğrafı yükleyince Gemini'nin tahminleri düzenlenebilir listede geliyor *(gerçek servisle — sen kontrol et)*
- [ ] Listeyi düzeltip onaylayınca stok artıyor, onaylamadan stok değişmiyor
- [ ] `.env` içindeki anahtarı geçici olarak silince sayfa çökmüyor, Türkçe uyarı çıkıyor, elle ekleme çalışıyor
- [ ] Mock testleri geçiyor
- [ ] `.env` dosyası git'e girmemiş (`git status` ile kontrol)
- [ ] Commit: `Faz 5: fotoğraftan ekleme`

---

## Faz 6 — Teslim (README, rapor, sunum)

**Prompt:**
```
CLAUDE.md'yi tekrar oku. Faz 6'yı yap: teslime hazırlık.
- Tüm testleri çalıştır, geçmeyen varsa düzelt (testi silerek veya atlayarak değil).
- Kodu baştan sona gözden geçir: CLAUDE.md kurallarına uymayan (karmaşık, İngilizce isimli, yorumsuz) yerleri sadeleştir. Değişiklikleri listele.
- README.md (Türkçe):
  * Proje adı ve 2-3 cümlelik tanım, ekran görüntüsü için yer tutucu
  * Kullanılan teknolojiler ve dolap/moduller/ altındaki her modülün bir cümlelik görevi
  * Kurulum: Python sürümü, venv (Windows ve Mac), pip install -r requirements.txt, .env.example'dan .env oluşturma, Gemini anahtarının aistudio.google.com'dan nasıl alınacağı, migrate, loaddata demo, runserver
  * Örnek demo akışı (aşağıdaki sunum senaryosuyla aynı)
  * Testlerin nasıl çalıştırılacağı ve neyi doğruladığı; gerçek API ile doğrulanan kısmın ayrıca belirtilmesi
  * Besin değeri kaynağı (docs/besin_kaynaklari.md'ye link)
  * Bilinen sınırlamalar (kalori tahmini yaklaşık, tanıma hatalı olabilir, bu yüzden kullanıcı onayı var)
- docs/rapor.md (2-4 sayfa): amaç, yöntem, sistem mimarisi (modül şeması, metin veya mermaid), veri modeli, algoritmalar (birim dönüşümü, eksik hesabı, atomik stok düşme), test sonuçları, sınırlamalar, gelecekte yapılabilecekler (dolap içi fotoğraf, son kullanma tarihi takibi, alışveriş listesi).
- docs/sunum_taslagi.md: 8-10 slaytlık taslak; her slayt için başlık, 3-4 madde ve konuşmacı notu. Bir slayt canlı demo senaryosu olsun:
  1. Stoğu göster, 2. Elle 1 soğan ekle, 3. Fotoğraf yükle ve tahminleri düzelt/onayla, 4. Tarifler: yapılabilenler ve "yumurta alırsan Menemen" önerisi, 5. Menemen için Yemeği yaptım, stoğun azaldığını göster, 6. Eksik malzemeyle denenince işlemin reddedildiğini göster.
- Özet ver: test sonucu, değişen dosyalar, GitHub'a koymadan önce kontrol listesi.
```

**Bitti sayılır:**
- [ ] `python manage.py test` tamamen geçiyor
- [ ] README'deki adımlarla sıfırdan (yeni klasöre clone edip) proje kurulup çalışıyor
- [ ] `docs/rapor.md` ve `docs/sunum_taslagi.md` var
- [ ] Demo senaryosu baştan sona bir kez prova edildi
- [ ] Depoda `.env` ve `db.sqlite3` yok
- [ ] Commit ve push: `Faz 6: teslim`
