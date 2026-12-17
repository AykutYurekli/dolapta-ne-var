# Dolapta Ne Var? — Akıllı Mutfak Asistanı

Mutfak tezgâhının fotoğrafını yüklersin; uygulama malzemeleri tanır, sen onaylayınca stoğa ekler. Stoktaki malzemelere göre yapabileceğin tarifleri gösterir, eksik malzeme varsa "2 adet yumurta alırsan Menemen yapabilirsin" gibi öneri verir. "Yemeği yaptım" dediğinde kullanılan malzemeleri stoktan düşer ve stoktaki malzemelerin tahmini kalorisini gösterir.

Mühendislikte Bilgisayar Uygulamaları (MBU) dersi dönem projesidir.

## Kullanılan teknolojiler

- **Django:** Web uygulamasının iskeleti; sayfaları, formları, SQLite veritabanındaki modelleri ve yönetim panelini sağlar.
- **OpenCV:** Yüklenen fotoğrafı okur, 1024 piksele küçültüp JPEG'e çevirir ve tarif fotoğraflarını 800 piksele indirir.
- **NumPy:** Yüklenen dosyanın baytlarını OpenCV'nin işleyebildiği sayı dizisine çevirir (OpenCV ve pandas ile birlikte kurulur).
- **pandas:** Yemek geçmişini tabloya çevirip günlük kaloriyi, en çok yapılan tarifleri ve en çok tüketilen malzemeleri hesaplar.
- **matplotlib:** İstatistik sayfasındaki 3 grafiği site renkleriyle bellekte PNG olarak çizer; diske dosya yazmaz.
- **Gemini API** (`google-genai`): Fotoğraftaki malzemeleri tanır ve stoktaki malzemelere göre yeni tarif önerir (varsayılan model `gemini-3.8-flash`, yedek `gemini-3.5-flash-lite`).
- **qrcode:** Ana sayfadaki "Telefonunla aç" kartı için sitenin yerel ağ adresini SVG QR koduna çevirir.
- **coverage:** Testlerin kodun yüzde kaçını çalıştırdığını ölçer ve satır satır HTML rapor üretir.

Ayrıca: SQLite (veritabanı), `python-dotenv` (API anahtarını `.env` dosyasından okur). Arayüz tek bir `style.css` dosyasıdır, JavaScript framework'ü yoktur; Nunito yazı tipi projeye gömülüdür, internetsiz çalışır.

![Ekran görüntüsü](docs/ekran_goruntusu.png)
<!-- Yer tutucu: Tarifler sayfasının ekran görüntüsünü docs/ekran_goruntusu.png olarak kaydet. -->

## Kod yapısı

### `dolap/moduller/` altındaki modüller

İş mantığı view'larda değil, bu modüllerdedir. View'lar sadece formu okur, modülü çağırır, sonucu şablona verir.

| Modül | Görevi |
|---|---|
| `birimler.py` | Adet ↔ gram dönüşümünü yapar (dönüşüm sadece burada yazılır) ve miktarı okunaklı yazar ("2 adet", "150.5 g"). |
| `malzeme_listesi.py` | Yazılan adı malzeme listesinde bulur (büyük/küçük harf ve Türkçe karakter farkı önemsiz), form önerilerini hazırlar. |
| `stok.py` | Stoğa ekler, listeler, günceller, siler; "Yemeği yaptım"da malzemeleri ya hep birlikte ya hiç düşmez. |
| `kalori.py` | Miktarı grama çevirip 100 g kalorisiyle çarparak tahmini kcal hesaplar. |
| `tarif_eslestirme.py` | Tarifi stokla karşılaştırır, eksikleri bulur, tarifleri sıralar ve öneri cümlesini kurar. |
| `goruntu_isleme.py` | OpenCV ile fotoğrafı okur, uzun kenarı en fazla 1024 piksele küçültür ve JPEG'e çevirir. |
| `qr.py` | Ana sayfadaki "Telefonunla aç" kartı için yerel adresi ve SVG QR kodunu hazırlar. |
| `ozet.py` | Ana sayfadaki 4 özet kartının sayılarını ve yapılabilen ilk 3 tarifi hazırlar. |
| `alisveris_listesi.py` | "🛒 Alışveriş listem": ürün ekler (aynı malzeme varsa miktarı gram üzerinden toplar), işaretler, siler; işaretlileri tek işlemde stoğa taşır. |
| `alisveris.py` | "Akıllı alışveriş": açgözlü (greedy) yöntemle en çok yeni tarif açan en fazla 3 malzemeyi ve alınacak miktarlarını seçer. |
| `gecmis.py` | "Yemeği yaptım" denilen yemekleri tarih ve toplam kalorisiyle kaydeder; örnek geçmişin tarihlerini bugüne kaydırır. |
| `istatistik.py` | Yemek geçmişini pandas ile özetler: son 14 günün günlük kalorisi, en çok yapılan 5 tarif, en çok tüketilen 5 malzeme (gram). |
| `grafikler.py` | matplotlib ile 3 grafiği site renkleriyle çizer. |
| `vikipedi.py` | Tarif fotoğrafını Vikipedi API'sinden bulur (önce Türkçe, sonra İngilizce), lisansını alır, kaynak tablosunu yazar. |
| `emoji.py` | Malzeme ve tarif adına göre emoji seçer (🍅 🥚 🧅 🧀; bilinmeyen malzemede 🥫). Tarif adında tanıdık kelime yoksa kategorinin emojisi kullanılır (Çorba 🥣). |
| `tanima_api.py` | Gemini bağlantısı (yedek model, 20 sn zaman aşımı, terminale kayıt). Fotoğrafı Gemini'ye gönderir, JSON cevabı malzeme listesine çevirir; hata olursa uygulamayı çökertmez. |
| `tarif_onerisi.py` | "✨ Yapay zekâya sor": stoğu miktarlarıyla Gemini'ye gönderip 3 tarif ister, listede olmayan malzemeleri atar, gerçek stokla "var / eksik" ayırır, öneriyi normal tarif olarak kaydeder. |

## Kurulum

Gereken: **Python 3.12 veya üstü** (proje Python 3.13 ile geliştirildi ve test edildi).

**1. Projeyi indir ve klasöre gir**
```
git clone <depo-adresi>
cd dolapta-ne-var
```

**2. Sanal ortam oluştur ve aç**

Windows (PowerShell veya CMD):
```
python -m venv venv
venv\Scripts\activate
```
PowerShell betik çalıştırmayı engellerse önce: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Mac / Linux:
```
python3 -m venv venv
source venv/bin/activate
```

**3. Paketleri kur**
```
pip install -r requirements.txt
```

**4. `.env` dosyasını oluştur**

`.env.example` dosyasını kopyalayıp adını `.env` yap.

Windows: `copy .env.example .env`  Mac / Linux: `cp .env.example .env`

**5. Gemini API anahtarı al**

1. https://aistudio.google.com adresine Google hesabınla gir.
2. **Get API key** → **Create API key** ile ücretsiz anahtar oluştur.
3. Anahtarı `.env` dosyasına yaz:
   ```
   GEMINI_API_KEY=buraya_anahtarin
   GEMINI_MODEL=
   GEMINI_YEDEK_MODEL=
   ```
   `GEMINI_MODEL` ve `GEMINI_YEDEK_MODEL` boş kalırsa `gemini-3.8-flash` ve `gemini-3.5-flash-lite` kullanılır.

`.env` dosyası `.gitignore` içindedir; **asla commit etme**. Anahtar olmadan da uygulama çalışır, sadece fotoğraftan ekleme yerine elle ekleme kullanılır.

**6. Veritabanını hazırla ve demo verisini yükle**
```
python manage.py migrate
python manage.py loaddata malzemeler
python manage.py demo_hazirla
```
`malzemeler` yaygın Türk mutfağı malzemelerinin listesidir (kalori ve adet gramlarıyla) ve demo verisinden **önce** yüklenir. Stoğa sadece bu listedeki malzemeler eklenebilir; yeni malzeme yalnızca admin panelinden eklenir. Tekrar yüklemek, admin'de ya da düzenleme ekranında değiştirdiğin gram/kalori değerlerini eski hâline döndürür.

`demo_hazirla` şunları yapar:
1. Stoktaki bütün kalemleri siler.
2. `demo.json`'u yükler: 8 stok kaydı ve 7 kategoride 31 tarif.
3. İstatistik sayfası için `gecmis.json`'daki 25 örnek yemek kaydını yükler ve tarihleri son 14 güne (en yenisi bugün) kaydırır. Bu adım tek başına da çalışır: `python manage.py gecmis_yukle`.

Malzeme listesine, yapay zekâdan kaydedilen tariflere ve gerçek yemek kayıtlarına dokunmaz; kayıtlar çoğalmaz.

Stoğu `loaddata demo` ile sıfırlamaya çalışma. Demodaki bir malzeme biterse stoktan silinir. Sonra elle yeniden eklenirse yeni bir numara alır ve `loaddata demo` "UNIQUE constraint failed" hatasıyla durur. Ayrıca sonradan eklenen malzemeler (ör. sucuk) stokta kalır. `loaddata gecmis` da çalışır ama tarihler sabit kalır ve zamanla "son 14 gün"ün dışına çıkar.

Örnek ya da prova kayıtlarını silmek için admin panelindeki "Yemek geçmişi" listesini kullan.

**7. Sunucuyu başlat**
```
python manage.py runserver
```
Tarayıcıda http://127.0.0.1:8000 adresini aç.

### Telefondan açmak (sunumda canlı fotoğraf için)

1. Sunucuyu yerel ağa açık başlat:
   ```
   python manage.py runserver 0.0.0.0:8000
   ```
2. Ayrı bir terminalde telefonda açılacak adresi öğren:
   ```
   python manage.py telefon_adresi
   ```
   Çıktı örneği: `Telefondan aç: http://192.168.1.35:8000`
   (Elle bulmak için: Windows'ta `ipconfig` → Wi-Fi altındaki **IPv4 Adresi**; Mac/Linux'ta `ifconfig`.)
3. Telefon bilgisayarla **aynı Wi-Fi ağında** olsun. Telefonun tarayıcısında bu adresi aç.
4. Windows güvenlik duvarı izin sorarsa **Özel ağlar**'a izin ver.
5. "Fotoğrafla Ekle" sayfasında fotoğraf alanına dokununca arka kamera açılır.

Notlar:
- `ALLOWED_HOSTS` `.env` dosyasından okunur. Boş bırakılırsa her adres kabul edilir (yerel ağ için). Kısıtlamak istersen: `ALLOWED_HOSTS=127.0.0.1,localhost,192.168.1.35`
- Telefondan gelen 5-10 MB'lık fotoğraflar sunucuda 1024 piksele küçültülür, en fazla 20 MB yüklenebilir.
- iPhone fotoğrafı HEIC formatında gelirse okunamaz; ekranda Türkçe uyarı çıkar. Kamerayla doğrudan çekmek ya da iPhone'da **Ayarlar > Kamera > Formatlar > En Uyumlu** seçmek sorunu çözer.
- Okul/kurum Wi-Fi'ları cihazların birbirini görmesini engelleyebilir. Bağlanamazsan telefonun **kişisel erişim noktasını** (hotspot) aç, bilgisayarı ona bağla ve `telefon_adresi` komutunu tekrar çalıştır.

### Tarif fotoğrafları (isteğe bağlı, internet gerekir)

Demo tariflerin fotoğrafları projede hazırdır (`dolap/static/dolap/tarifler/`), site internetsiz çalışır. 31 tarifin tamamında fotoğraf var; 12'si (Çılbır, Yayla Çorbası, İzmir Köfte, Tavuk Sote, Nohut Yemeği, Zeytinyağlı Taze Fasulye, Zeytinyağlı Pırasa, İmam Bayıldı, Şehriyeli Pilav, Fırın Makarna, Patates Salatası, İrmik Helvası) elle eklenmiştir; bunların kaynağı `docs/fotograf_kaynaklari.md` içinde "elle eklendi (Vikipedi/Pexels)" diye not edilmiştir. Elle eklenen bir fotoğrafı `demo.json`a işlemek için dosya adını tarifin `fotograf` alanına yazmak yeter; `loaddata` ve `demo_hazirla` fotoğrafları silmez. Büyük dosyalar (800 pikselden uzun kenarlı) OpenCV ile küçültülmüş olmalıdır. Yeniden indirmek ya da yeni tariflere fotoğraf bulmak için:
```
python manage.py fotograf_indir                   # fotoğrafı olmayan tarifler
python manage.py fotograf_indir --tarif "Çılbır"  # tek tarif
python manage.py fotograf_indir --hepsi           # hepsi yeniden
```
- Wikimedia çok istek gelince 429 döner. `.env` içindeki `WIKI_ILETISIM` boşsa komut istekler arasında 7 saniye bekler. Hata alırsan birkaç saat sonra tekrar dene.
- Uygun fotoğrafı olmayan tarifler `vikipedi.py` içindeki `UYGUN_FOTOGRAF_YOK` listesindedir.
- Her tarif için önce Türkçe Vikipedi'de, bulunamazsa İngilizce Vikipedi'de sayfa başlığıyla aranır; API anahtarı gerekmez.
- Fotoğraf 800 piksel genişliğe küçültülür. Dosya sayfası, yazar ve lisans [docs/fotograf_kaynaklari.md](docs/fotograf_kaynaklari.md) dosyasına yazılır.
- Tarif adı Vikipedi başlığından farklıysa (ör. "Menemen" başlığı İzmir'in ilçesidir) `dolap/moduller/vikipedi.py` içindeki `TURKCE_BASLIKLAR` ve `INGILIZCE_ADLAR` sözlüklerine eklenir.
- Fotoğrafı bulunamayan tarifte emoji gösterilir. İnternet yoksa komut Türkçe hata verir ve hiçbir dosyayı değiştirmez.
- Komutu çalıştırdıktan sonra fotoğraf yollarını `dolap/fixtures/demo.json` dosyasına da yaz; yoksa `loaddata demo` fotoğrafları boşaltır.

İsteğe bağlı: tarif eklemek için `python manage.py createsuperuser` ile yönetici oluştur, http://127.0.0.1:8000/admin adresinden gir.

## Sunumdan önce

Sunum günü, sunumdan önce bu komutları sırayla çalıştır (proje klasöründe):

```
venv\Scripts\activate                  (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py demo_hazirla
python manage.py test
python manage.py runserver 0.0.0.0:8000
```

Sonra ikinci bir terminalde (sanal ortam açıkken):
```
python manage.py telefon_adresi
```

| Komut | Neden |
|---|---|
| `pip install -r requirements.txt` | Başka bir bilgisayarda sunuyorsan eksik paketleri kurar; kuruluysa bir şey değiştirmez. |
| `migrate` | Veritabanı tabloları güncel olsun. |
| `demo_hazirla` | Stok demo hâline döner (Menemen ve Peynirli Makarna "şimdi yapılabilir" olur), İstatistik grafiği bugüne göre dolar. Prova sırasında yaptığın değişiklikler stoktan silinir. |
| `test` | Her şeyin çalıştığını sunumdan önce gör. Sonuç "OK" olmalı. |
| `runserver 0.0.0.0:8000` | Siteyi bilgisayarda (http://127.0.0.1:8000) ve aynı Wi-Fi'daki telefonda açar. |
| `telefon_adresi` | Telefonda açılacak adresi yazar; ana sayfadaki QR kod da aynı adresi gösterir. |

Kontrol listesi:
- `.env` içinde `GEMINI_API_KEY` dolu olsun; "📷 Fotoğrafla Ekle" ve "✨ Yapay zekâya sor" buna bağlı. İnternet bağlantısı gerekir.
- Prova sırasında "Yemeği yaptım" dediğin yemekler İstatistik sayfasında gerçek kayıt olarak kalır. Temiz bir grafik istiyorsan bunları admin panelindeki "Yemek geçmişi" listesinden sil.
- Okul Wi-Fi'ı telefonla bağlantıyı engellerse telefonun kişisel erişim noktasını aç ve `telefon_adresi`'ni tekrar çalıştır (bkz. "Telefondan açmak").
- Yedek plan: Gemini cevap vermezse uygulama Türkçe mesaj gösterir. Bu durumda malzemeleri "Dolabım → + Malzeme ekle" ile elle ekle.

## Örnek demo akışı

Başlamadan önce `python manage.py demo_hazirla` ile stoğu demo hâline döndür.

1. **Ana sayfa:** Karşılama alanı, 4 özet kartı (malzeme sayısı, toplam tahmini kcal, yapılabilen ve 1-2 malzemesi eksik tarif sayısı) ve şu an yapılabilen tarifler. Kartlara tıklayınca ilgili sayfa açılır.
2. **Stoğu göster:** "Dolabım" sayfasında malzemeler, miktarlar ve "Tahmini kcal" sütunu ile toplam tahmini kalori.
3. **Elle 1 soğan ekle:** "+ Malzeme ekle" ile 1 adet soğan ekle. Yeni satır açılmaz; soğan 2'den 3'e çıkar.
4. **Fotoğraf yükle:** "Fotoğrafla Ekle" sayfasında tezgâh fotoğrafı yükle. "Malzemeler tanınıyor..." yazısından sonra tahminler düzenlenebilir tabloda gelir. Yanlış satırın "Ekle" işaretini kaldır, miktarları düzelt, "Onayla ve stoğa ekle" de. Onaydan önce stok değişmez.
5. **Tarifler:** Üstte "Şimdi yapabileceklerin" (Menemen, Peynirli Makarna), altta "Biraz alışverişle yapabileceklerin" ve öneri cümleleri (ör. "1 adet yumurta alırsan Omlet yapabilirsin.").
6. **Yemeği yaptım:** Menemen → "Yemeği yaptım". "Afiyet olsun! Stok güncellendi." mesajı gelir; domates 3 → 1, yumurta 2 → 0 olduğu için listeden kalkar.
7. **Yapay zekâya sor:** Tarifler sayfasında "✨ Yapay zekâya sor" de. "Tarifler düşünülüyor..." yazısından 5-15 saniye sonra 3 öneri gelir: dolapta olan malzemeler yeşil, alınması gerekenler hardal renkte. Birini "Tariflerime kaydet" ile kaydet; Tarifler listesinde fotoğrafsız, kategori emojisiyle görünür. (API anahtarı gerekir.)
8. **İstatistik:** "📊 İstatistik" sayfasında 3 özet sayı ve 3 grafik. Az önce yapılan Menemen bugünün kalorisine eklenmiştir.
9. **Eksik malzemeyle dene:** Menemen'e tekrar git, "Yemeği yaptım" de. İşlem reddedilir, "Yumurta: 2 adet eksik" kırmızı listede görünür ve stok hiç değişmez. Tarifler sayfasında artık "2 adet yumurta alırsan Menemen yapabilirsin." yazar.

## Testler

```
python manage.py test
```

**247 test** vardır ve hepsi geçer. **Test kapsamı: %96** (ölçülen 1480 kod satırının 1427'si testler sırasında çalışıyor). Gemini testleri **gerçek API'yi çağırmaz**; Gemini istemcisi `unittest.mock` ile taklit edilir. Bu yüzden testler anahtarsız ve internetsiz çalışır.

Kapsamı ölçmek ve HTML raporu üretmek için:
```
python -m coverage run manage.py test
python -m coverage report
python -m coverage html
```
Rapor `htmlcov/index.html` dosyasındadır; tarayıcıda açınca hangi satırın test edilmediği kırmızıyla görünür. Ayarlar `.coveragerc` içindedir: testlerin kendisi (`tests.py`) ve migration'lar ölçüme girmez. `htmlcov/` commit edilmez.

Kapsamın %100 olmaması bilinçlidir. Kalan satırlar çoğunlukla nadir hata dallarıdır (ör. ağ kartı bulunamazsa). `mutfak/asgi.py` ve `mutfak/wsgi.py` ise yalnızca sunucuya kurulumda (deploy) çalışır.

| Alan | Test sayısı | Neyi doğrular |
|---|---|---|
| Birimler ve stok | 19 | Adet-gram dönüşümü, miktar yazımı, aynı malzeme eklenince miktarın toplanması, farklı birimin stoğun birimine çevrilmesi, düzenleme, silme (GET silmez, POST siler), ad gösterimi |
| Kalori | 10 | Gram ve adet girişinde kcal, yuvarlama, veri yoksa "veri yok", toplam |
| Tarif eşleştirme | 17 | Yapılabilirlik, eksik miktarı (gram ve adet, 1.2 adet → 2 adet), adet-gram karışık karşılaştırma, sıralama, öneri cümlesi, gramajı bilinmeyen malzemede çökmeme |
| Yemeği yaptım | 9 | Doğru düşme (3 − 2 = 1), gram stoktan adet düşme, 0'a inen kaydın silinmesi, eksik varken **hiçbir** kaydın değişmemesi |
| Görüntü işleme | 6 | 3000×2000 → 1024×683 küçültme, oranın korunması, JPEG çıktı, bozuk/boş dosyada hata |
| Gemini modülü (mock) | 29 | JSON ayrıştırma, anahtar yok / ağ hatası / zaman aşımı mesajları, 20 sn zaman aşımı ve tekrar denemenin kapalı olması, 503/504'te yedek modele geçiş, prompt'a bilinen malzeme adlarının eklenmesi |
| Tarif fotoğrafları (mock) | 30 | Vikipedi cevabını ayrıştırma, Türkçe bulunamazsa İngilizce adla arama, farklı Türkçe başlık (Menemen → Menemen (yemek)), 800 px'e küçültme, User-Agent ve bekleme, 429'da bir kez tekrar deneme, internet yokken hiçbir dosyanın değişmemesi, kaynak tablosu, fotoğrafın 3 sayfada görünmesi ve fotoğrafsız tarifte emoji |
| Malzeme listesi | 11 | Listede olmayan adın reddedilmesi, "sogan" → "soğan" eşleşmesi, formlarda öneri listesi, onay tablosunda kırmızı satır, tek "Miktar" sütunu |
| Tasarım | 13 | Malzeme/tarif emojileri (bilinmeyende 🥫), ana sayfa özet sayıları (yapılabilen, 1-2 eksikli), en fazla 3 tarif kartı, boş stokta çökmeme, aktif menü vurgusu, yazı tipinin internetsiz yüklenmesi |
| Telefondan kullanım | 13 | HEIC dosyasında Türkçe uyarı, 20 MB sınırı, 4032×3024 telefon fotoğrafının 1024×768'e inmesi ve sayfadan işlenmesi, kamera açan `capture` alanı, yerel ağ IP adresiyle erişim, `telefon_adresi` komutu, "Telefonunla aç" QR kartı (IP bulunamazsa gizlenmesi) |
| Yapay zekâ tarif önerisi (mock) | 26 | Listede olmayan malzemenin atılması, "sogan" → "soğan", tuz/su/karabiberin yazılmaması, bozuk JSON, prompt'a stok miktarlarının gitmesi, yedek model ve zaman aşımı, var/eksik ayrımının gerçek stokla yapılması, kaydetme ve aynı adın tekrar kaydedilmemesi, boş stokta API'nin çağrılmaması, kategori emojisi |
| Akıllı alışveriş | 14 | Boş stok, her şeyi olan stok, 1 eksikli tarifler, eşitlik, hiçbir tarifin açılmaması, alınacak miktar, sayfadaki mesajlar |
| İstatistik | 22 | Kaydın yalnızca başarılı düşüşte oluşması, 14 günlük toplam, Türkiye saati, ilk 5 listeleri, gram dönüşümü, PNG üretimi, boş geçmiş mesajı, `gecmis_yukle` (gerçek kayıtların kaydırılmaması dahil) |
| Tarif arama ve demo verisi | 15 | Ad ve malzemeyle arama (Türkçe harf farkı önemsiz), kategori filtresi, sonuç yoksa mesaj, demo stoğuyla Menemen'in en üstte çıkması, 31 tarifin her kategoriye dağılması, her malzemenin kalori ve adet gramının olması, hiçbir tarifin gramaj hatası vermemesi, fotoğraf dosyalarının ve kaynaklarının bulunması |
| Demo hazırlama | 5 | Provadan sonra (biten ve yeniden eklenen yumurta, fazladan sucuk) stoğun demo hâline dönmesi, kaydedilmiş tariflerin silinmemesi, bütün tariflerin fotoğrafının ve dosyasının demo_hazirla sonrası da durması, loaddata ile elle eklenen fotoğrafın geri gelmesi, kaynak tablosundaki "elle eklendi" notu |
| Fotoğraf sayfa akışı | 8 | Yüklemede stoğun değişmemesi, onayda artması, "Ekle" işaretsiz satırın eklenmemesi, anahtarsız sayfanın çökmemesi ve elle eklemenin çalışması |

**Gerçek servisle ayrıca doğrulanması gerekenler** (testler bunları kapsamaz):
- Gemini'nin anahtarla gerçekten cevap vermesi ve gerçek fotoğraftaki malzemeleri ne kadar doğru tanıdığı.
- Geçersiz anahtar, kota dolması veya gerçek 503 durumunda terminale düşen hata ve ekrandaki Türkçe mesaj.

Fotoğraf yüklendiğinde `runserver` terminalinde hangi modelin cevap verdiği ve isteğin kaç saniye sürdüğü yazar:
```
[Görüntü tanıma] Cevap veren model: gemini-3.8-flash | istek 4.3 saniye sürdü.
```

## Besin değeri kaynağı

Kalori değerleri USDA FoodData Central'ın çiğ/ham ürün kayıtlarından alınmış yuvarlanmış ortalamalardır. Tablo ve kaynaklar: [docs/besin_kaynaklari.md](docs/besin_kaynaklari.md)

## Bilinen sınırlamalar

- **Kalori tahminidir.** Ortalama besin değerleri ve ortalama adet gramlarıyla (ör. 1 yumurta = 50 g) hesaplanır; gerçek ürün farklı olabilir.
- **Yapay zekâ tarif önerileri kontrol edilmeden gösterilir.** Malzeme adları listeye göre süzülür ama miktar ve yapılış modelin tahminidir. Tuz, su ve karabiber malzeme olarak yazılmaz (demo tariflerinde olduğu gibi).
- **Görüntü tanıma hatalı olabilir.** Model malzemeyi yanlış tanıyabilir, kaçırabilir veya miktarı yanlış tahmin edebilir. Bu yüzden tahminler stoğa doğrudan yazılmaz; kullanıcı tabloyu düzeltip onaylar.
- **Gemini ücretsiz katmanı** kota ve hız sınırına tabidir; yoğun saatlerde 503 dönebilir. Bu durumda yedek model bir kez denenir. İstek 20 saniyede cevap vermezse kullanıcıya Türkçe mesaj gösterilir.
- **Stoğa sadece listedeki malzemeler eklenir;** yeni malzeme admin panelinden (`/admin`) tanımlanır.
- **Gramajı bilinmeyen adetli malzeme** (ör. gramla ölçülen bir malzemeyi "adet" girmek) için adet-gram dönüşümü yapılamaz; ilgili tarifte "Gramaj bilinmiyor" uyarısı çıkar. Stok düzenleme ekranından "1 adet kaç gram?" girilerek düzeltilir.
- Tek kullanıcılı, yerel çalışan bir prototiptir; kullanıcı hesabı ve sunucuya kurulum (deploy) ayarları yoktur.

## Dokümanlar

- [docs/rapor.md](docs/rapor.md): proje raporu
- [docs/sunum_taslagi.md](docs/sunum_taslagi.md): sunum taslağı
- [docs/besin_kaynaklari.md](docs/besin_kaynaklari.md): kalori kaynakları
- [docs/fotograf_kaynaklari.md](docs/fotograf_kaynaklari.md): tarif fotoğraflarının kaynakları ve lisansları
