# Dolapta Ne Var? — Akıllı Mutfak Asistanı

Mutfak tezgâhının fotoğrafını yüklersin; uygulama malzemeleri tanır, sen onaylayınca stoğa ekler. Stoktaki malzemelere göre yapabileceğin tarifleri gösterir, eksik malzeme varsa "2 adet yumurta alırsan Menemen yapabilirsin" gibi öneri verir. "Yemeği yaptım" dediğinde kullanılan malzemeleri stoktan düşer ve stoktaki malzemelerin tahmini kalorisini gösterir.

Mühendislikte Bilgisayar Uygulamaları (MBU) dersi dönem projesidir.

![Ekran görüntüsü](docs/ekran_goruntusu.png)
<!-- Yer tutucu: Tarifler sayfasının ekran görüntüsünü docs/ekran_goruntusu.png olarak kaydet. -->

## Kullanılan teknolojiler

| Konu | Teknoloji |
|---|---|
| Web uygulaması | Django (fonksiyon tabanlı view'lar, Django şablonları) |
| Veritabanı | SQLite |
| Fotoğraf hazırlama | OpenCV (`opencv-python`) |
| Görüntü tanıma | Google Gemini API (`google-genai`), varsayılan model `gemini-3.8-flash`, yedek `gemini-3.5-flash-lite` |
| Gizli ayarlar | `.env` dosyası, `python-dotenv` |
| Arayüz | Tek `style.css`, JavaScript framework yok |
| Testler | Django test aracı (`python manage.py test`) |

### `dolap/moduller/` altındaki modüller

İş mantığı view'larda değil, bu modüllerdedir. View'lar sadece formu okur, modülü çağırır, sonucu şablona verir.

| Modül | Görevi |
|---|---|
| `birimler.py` | Adet ↔ gram dönüşümünü yapar (dönüşüm sadece burada yazılır) ve miktarı okunaklı yazar ("2 adet", "150.5 g"). |
| `stok.py` | Stoğa ekler, listeler, günceller, siler; "Yemeği yaptım"da malzemeleri ya hep birlikte ya hiç düşmez. |
| `kalori.py` | Miktarı grama çevirip 100 g kalorisiyle çarparak tahmini kcal hesaplar. |
| `tarif_eslestirme.py` | Tarifi stokla karşılaştırır, eksikleri bulur, tarifleri sıralar ve öneri cümlesini kurar. |
| `goruntu_isleme.py` | OpenCV ile fotoğrafı okur, uzun kenarı en fazla 1024 piksele küçültür ve JPEG'e çevirir. |
| `tanima_api.py` | Fotoğrafı Gemini'ye gönderir, JSON cevabı malzeme listesine çevirir; hata olursa uygulamayı çökertmez. |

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
python manage.py loaddata demo
```
Demo verisi: 13 malzeme (kalori ve adet gramlarıyla), 8 stok kaydı ve 6 tarif (Menemen, Omlet, Çoban Salata, Peynirli Makarna, Fırın Patates, Sade Pilav).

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
5. "Fotoğraftan Ekle" sayfasında fotoğraf alanına dokununca arka kamera açılır.

Notlar:
- `ALLOWED_HOSTS` `.env` dosyasından okunur. Boş bırakılırsa her adres kabul edilir (yerel ağ için). Kısıtlamak istersen: `ALLOWED_HOSTS=127.0.0.1,localhost,192.168.1.35`
- Telefondan gelen 5-10 MB'lık fotoğraflar sunucuda 1024 piksele küçültülür, en fazla 20 MB yüklenebilir.
- iPhone fotoğrafı HEIC formatında gelirse okunamaz; ekranda Türkçe uyarı çıkar. Kamerayla doğrudan çekmek ya da iPhone'da **Ayarlar > Kamera > Formatlar > En Uyumlu** seçmek sorunu çözer.
- Okul/kurum Wi-Fi'ları cihazların birbirini görmesini engelleyebilir. Bağlanamazsan telefonun **kişisel erişim noktasını** (hotspot) aç, bilgisayarı ona bağla ve `telefon_adresi` komutunu tekrar çalıştır.

İsteğe bağlı: tarif eklemek için `python manage.py createsuperuser` ile yönetici oluştur, http://127.0.0.1:8000/admin adresinden gir.

## Örnek demo akışı

Başlamadan önce `python manage.py loaddata demo` ile stoğu demo hâline döndür.

1. **Stoğu göster:** Stok sayfasında malzemeler, miktarlar ve "Tahmini kcal" sütunu ile toplam tahmini kalori.
2. **Elle 1 soğan ekle:** "+ Malzeme ekle" ile 1 adet soğan ekle. Yeni satır açılmaz; soğan 2'den 3'e çıkar.
3. **Fotoğraf yükle:** "Fotoğraftan Ekle" sayfasında tezgâh fotoğrafı yükle. "Malzemeler tanınıyor..." yazısından sonra tahminler düzenlenebilir tabloda gelir. Yanlış satırın "Ekle" işaretini kaldır, miktarları düzelt, "Onayla ve stoğa ekle" de. Onaydan önce stok değişmez.
4. **Tarifler:** Üstte "Şimdi yapabileceklerin" (Menemen, Peynirli Makarna), altta "Biraz alışverişle yapabileceklerin" ve öneri cümleleri (ör. "1 adet yumurta alırsan Omlet yapabilirsin.").
5. **Yemeği yaptım:** Menemen → "Yemeği yaptım". "Afiyet olsun! Stok güncellendi." mesajı gelir; domates 3 → 1, yumurta 2 → 0 olduğu için listeden kalkar.
6. **Eksik malzemeyle dene:** Menemen'e tekrar git, "Yemeği yaptım" de. İşlem reddedilir, "Yumurta: 2 adet eksik" kırmızı listede görünür ve stok hiç değişmez. Tarifler sayfasında artık "2 adet yumurta alırsan Menemen yapabilirsin." yazar.

## Testler

```
python manage.py test
```

109 test vardır ve hepsi geçer. Gemini testleri **gerçek API'yi çağırmaz**; Gemini istemcisi `unittest.mock` ile taklit edilir. Bu yüzden testler anahtarsız ve internetsiz çalışır.

| Alan | Test sayısı | Neyi doğrular |
|---|---|---|
| Birimler ve stok | 19 | Adet-gram dönüşümü, miktar yazımı, aynı malzeme eklenince miktarın toplanması, farklı birimin stoğun birimine çevrilmesi, düzenleme, silme (GET silmez, POST siler), ad gösterimi |
| Kalori | 10 | Gram ve adet girişinde kcal, yuvarlama, veri yoksa "veri yok", toplam |
| Tarif eşleştirme | 17 | Yapılabilirlik, eksik miktarı (gram ve adet, 1.2 adet → 2 adet), adet-gram karışık karşılaştırma, sıralama, öneri cümlesi, gramajı bilinmeyen malzemede çökmeme |
| Yemeği yaptım | 9 | Doğru düşme (3 − 2 = 1), gram stoktan adet düşme, 0'a inen kaydın silinmesi, eksik varken **hiçbir** kaydın değişmemesi |
| Görüntü işleme | 6 | 3000×2000 → 1024×683 küçültme, oranın korunması, JPEG çıktı, bozuk/boş dosyada hata |
| Gemini modülü (mock) | 28 | JSON ayrıştırma, anahtar yok / ağ hatası / zaman aşımı mesajları, 20 sn zaman aşımı ve tekrar denemenin kapalı olması, 503/504'te yedek modele geçiş, prompt'a bilinen malzeme adlarının eklenmesi |
| Telefondan kullanım | 11 | HEIC dosyasında Türkçe uyarı, 20 MB sınırı, 4032×3024 telefon fotoğrafının 1024×768'e inmesi ve sayfadan işlenmesi, kamera açan `capture` alanı, yerel ağ IP adresiyle erişim, `telefon_adresi` komutu |
| Fotoğraf sayfa akışı | 9 | Yüklemede stoğun değişmemesi, onayda artması, "Ekle" işaretsiz satırın eklenmemesi, anahtarsız sayfanın çökmemesi ve elle eklemenin çalışması |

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
- **Görüntü tanıma hatalı olabilir.** Model malzemeyi yanlış tanıyabilir, kaçırabilir veya miktarı yanlış tahmin edebilir. Bu yüzden tahminler stoğa doğrudan yazılmaz; kullanıcı tabloyu düzeltip onaylar.
- **Gemini ücretsiz katmanı** kota ve hız sınırına tabidir; yoğun saatlerde 503 dönebilir. Bu durumda yedek model bir kez denenir. İstek 20 saniyede cevap vermezse kullanıcıya Türkçe mesaj gösterilir.
- **Gramajı bilinmeyen adetli malzeme** (yeni eklenen malzemeler) için adet-gram dönüşümü yapılamaz; ilgili tarifte "Gramaj bilinmiyor" uyarısı çıkar. Stok düzenleme ekranından "1 adet kaç gram?" girilerek düzeltilir.
- Tek kullanıcılı, yerel çalışan bir prototiptir; kullanıcı hesabı ve sunucuya kurulum (deploy) ayarları yoktur.

## Dokümanlar

- [docs/rapor.md](docs/rapor.md): proje raporu
- [docs/sunum_taslagi.md](docs/sunum_taslagi.md): sunum taslağı
- [docs/besin_kaynaklari.md](docs/besin_kaynaklari.md): kalori kaynakları
