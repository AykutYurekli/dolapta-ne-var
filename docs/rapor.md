# Dolapta Ne Var? — Proje Raporu

**Ders:** Mühendislikte Bilgisayar Uygulamaları (MBU)
**Proje:** Akıllı mutfak asistanı (web uygulaması)

## 1. Amaç

Evde "ne pişirsem?" sorusu çoğu zaman elde hangi malzemenin ne kadar olduğunu bilmemekten kaynaklanır. Bu projenin amacı, mutfaktaki malzemeleri takip eden ve bu malzemelere göre yemek öneren basit bir web uygulaması geliştirmektir. Uygulama:

1. Tezgâh fotoğrafındaki malzemeleri yapay zekâ ile tanır, kullanıcı onaylayınca stoğa ekler.
2. Stoğu elle eklemeye, düzenlemeye ve silmeye izin verir; malzemelerin tahmini kalorisini gösterir.
3. Stoğa göre yapılabilecek tarifleri listeler, eksik malzemesi olan tarifler için "2 adet yumurta alırsan Menemen yapabilirsin." gibi öneri verir.
4. "Yemeği yaptım" denildiğinde kullanılan malzemeleri stoktan güvenli biçimde (ya hepsi ya hiçbiri) düşer.

Tasarımda temel ilke **sadeliktir**: kod, temel Python bilen birinin her fonksiyonu açıklayabileceği biçimde yazılmıştır.

## 2. Yöntem

- **Web çatısı:** Django. Tek uygulama (`dolap`), fonksiyon tabanlı view'lar, Django şablonları ve tek bir CSS dosyası. JavaScript yalnızca bir satırdır ("Malzemeler tanınıyor..." yazısını göstermek için).
- **Veritabanı:** SQLite (Django varsayılanı).
- **Görüntü hazırlama:** OpenCV. Fotoğraf okunur, uzun kenarı en fazla 1024 piksele küçültülür ve JPEG'e çevrilir. Böylece servise gönderilen veri küçülür, istek hızlanır.
- **Görüntü tanıma:** Google Gemini API (`google-genai` paketi). Modelden belirli bir JSON şemasında (`[{"ad", "miktar", "birim"}]`) cevap istenir. Ana model `gemini-3.8-flash`, yedek model `gemini-3.5-flash-lite`'tır; ikisi de ücretsiz katmanda ve görsel girişlidir.
- **Katmanlı yapı:** İş mantığı `dolap/moduller/` altındaki saf Python modüllerindedir. View'lar yalnızca formu okur, modül fonksiyonunu çağırır ve sonucu şablona verir. Bu ayrım hem test etmeyi hem anlatmayı kolaylaştırır.
- **Geliştirme süreci:** Proje 7 fazda (kurulum, stok, kalori, tarif, yemeği yaptım, fotoğraf, teslim) adım adım geliştirildi. Her fazın sonunda testler çalıştırıldı ve ayrı commit atıldı.

## 3. Sistem mimarisi

```mermaid
flowchart TD
    K[Kullanıcı / Tarayıcı] --> V[views.py<br/>formu oku, modülü çağır, şablonu döndür]
    V --> S[stok.py]
    V --> T[tarif_eslestirme.py]
    V --> KA[kalori.py]
    V --> G[goruntu_isleme.py<br/>OpenCV]
    V --> A[tanima_api.py]
    A -->|JPEG + prompt| GEM[(Google Gemini API)]
    S --> B[birimler.py<br/>adet ↔ gram]
    T --> B
    KA --> B
    S --> DB[(SQLite)]
    T --> DB
```

Fotoğraftan ekleme akışı:

```
Fotoğraf yükle → goruntu_isleme.fotografi_hazirla (oku, küçült, JPEG)
              → tanima_api.malzemeleri_tani (Gemini, JSON)
              → düzenlenebilir onay tablosu (stok DEĞİŞMEZ)
              → "Onayla ve stoğa ekle" → stok.coklu_stoga_ekle (atomik)
```

| Modül | Görevi |
|---|---|
| `birimler.py` | Adet ↔ gram dönüşümü ve miktarın okunaklı yazımı. Dönüşüm yalnızca burada yazılır. |
| `stok.py` | Stok ekleme/listeleme/güncelleme/silme, tariften atomik düşme. |
| `kalori.py` | Tahmini kcal hesabı. |
| `tarif_eslestirme.py` | Eksik bulma, tarif sıralama, öneri cümlesi. |
| `goruntu_isleme.py` | OpenCV ile fotoğraf hazırlama. |
| `tanima_api.py` | Gemini çağrısı, JSON ayrıştırma, hata yönetimi. |

## 4. Veri modeli

```mermaid
erDiagram
    Malzeme ||--o| StokKalemi : "stokta (en fazla 1 kayıt)"
    Malzeme ||--o{ TarifMalzemesi : "kullanılır"
    Tarif ||--o{ TarifMalzemesi : "içerir"
    Malzeme { string ad "benzersiz, küçük harf"
              string varsayilan_birim "adet / gram"
              float adet_gram "1 adetin ortalama gramı"
              float kalori_100g "100 g başına kcal" }
    StokKalemi { float miktar
                 string birim }
    Tarif { string ad
            string aciklama
            text yapilis }
    TarifMalzemesi { float miktar
                     string birim }
```

- **Malzeme:** Bir malzemenin tanımıdır. Ad kaydedilirken küçük harfe çevrilir (Türkçe I/İ kuralına uygun). Ekranda baş harfi büyük gösterilir.
- **StokKalemi:** Malzeme başına **tek** kayıt vardır (`OneToOneField`). Aynı malzeme tekrar eklenince yeni satır açılmaz, miktar toplanır.
- **Tarif / TarifMalzemesi:** Bir tarifin hangi malzemeden hangi birimde ne kadar istediği.

## 5. Algoritmalar

### 5.1 Birim dönüşümü

Bir malzeme stokta "adet", tarifte "gram" olabilir (veya tersi). Karşılaştırmalar her zaman grama çevrilerek yapılır:

```
gram_cinsinden(malzeme, miktar, birim):
    birim adet ise → miktar × malzeme.adet_gram
    birim gram ise → miktar
```

Gramdan adede dönüş `gram ÷ adet_gram` ile yapılır. `adet_gram` bilinmiyorsa (0) dönüşüm yapılamaz; Türkçe bir hata verilir ve ilgili tarifte "Gramaj bilinmiyor" uyarısı gösterilir. Uygulama çökmez.

### 5.2 Kalori hesabı

```
tahmini_kcal = yuvarla( gram_cinsinden(miktar) × kalori_100g ÷ 100 )
```

Örnek: 2 yumurta = 2 × 50 g = 100 g → 100 × 143 ÷ 100 = **143 kcal**. Kalori verisi yoksa sonuç "veri yok" olarak gösterilir ve toplama katılmaz.

### 5.3 Eksik hesabı ve öneri

Her tarif malzemesi için:

1. `gereken_gram` ve `stoktaki_gram` hesaplanır.
2. `stoktaki_gram ≥ gereken_gram` ise malzeme yeterlidir.
3. Değilse `eksik = gereken_gram − stoktaki_gram` tarifteki birime çevrilir. Birim adet ise **yukarı yuvarlanır**: 1,2 adet eksikse 2 adet alınmalıdır.

Ondalık sayılardaki küçük yuvarlama hatalarını önlemek için 0,0001'lik bir pay kullanılır. Tarifler önce eksik sayısına, sonra ada göre sıralanır; eksiği olmayanlar "Şimdi yapabileceklerin" bölümüne düşer. Öneri cümlesi eksiklerden kurulur: tek eksikte "2 adet yumurta alırsan Menemen yapabilirsin.", birden fazlasında "2 adet yumurta ve 50 g peynir alırsan Omlet yapabilirsin."

### 5.4 Atomik stok düşme ("Yemeği yaptım")

Bir malzeme düşülüp diğeri yetersiz çıkarsa stok tutarsız kalır. Bunu önlemek için:

1. Önce `eksikleri_bul` ile **tüm** malzemeler kontrol edilir.
2. Bir tane bile eksik varsa **hiçbir** kayıt değiştirilmez, eksikler kırmızı listede gösterilir.
3. Eksik yoksa tüm düşmeler tek bir `transaction.atomic()` bloğu içinde yapılır. Tarif birimi stoğun birimine çevrilerek düşülür (ör. 2 adet yumurta → 100 g). Miktarı 0'a inen kayıt silinir. Blok içinde beklenmedik bir hata olursa veritabanı tüm değişiklikleri geri alır.

Fotoğraftan gelen satırların onayı da aynı yaklaşımla (`coklu_stoga_ekle`) yapılır: bir satır hatalıysa hiçbiri eklenmez.

### 5.5 Görüntü tanımada hata yönetimi

- API anahtarı yoksa sayfa önceden uyarı gösterir; elle ekleme çalışmaya devam eder.
- İstek en fazla 20 saniye bekler, paketin otomatik tekrar denemesi kapalıdır. Model en düşük "düşünme" seviyesinde çalıştırılır.
- Ana model 503 (servis meşgul) veya 504 verirse yedek modelle **bir kez** daha denenir.
- Her hata kullanıcıya anlaşılır Türkçe mesajla gösterilir; gerçek hata, cevap veren model ve istek süresi geliştirici için terminale yazılır.
- Prompt'a veritabanındaki malzeme adları eklenir; model "yeşil biber" yerine "biber" gibi mevcut adı kullanır, böylece stokta aynı malzeme iki kez açılmaz.

## 6. Test sonuçları

`python manage.py test` ile **98 test çalıştırıldı, 98'i geçti** (Python 3.13.5, Django 6.1.4, google-genai 3.9.0).

| Alan | Test | Öne çıkan doğrulamalar |
|---|---|---|
| Birimler ve stok | 19 | Aynı malzeme eklenince toplama, birim çevirme, düzenleme, silmenin yalnızca POST ile olması |
| Kalori | 10 | 2 yumurta = 143 kcal, veri yoksa "veri yok" |
| Tarif eşleştirme | 17 | 1 yumurta varken Menemen için "1 adet" eksik, 0,8 adet stokta → 2 adet eksik, sıralama, öneri cümlesi |
| Yemeği yaptım | 9 | 3 domates − 2 = 1, eksik varken stoğun hiç değişmemesi |
| Görüntü işleme | 6 | 3000×2000 → 1024×683, bozuk dosyada hata |
| Gemini modülü | 28 | JSON ayrıştırma, zaman aşımı, 503/504'te yedek model |
| Fotoğraf akışı | 9 | Onaydan önce stoğun değişmemesi, anahtarsız çalışma |

Gemini testlerinde gerçek API çağrılmaz; istemci `unittest.mock` ile taklit edilir. Böylece testler anahtarsız, internetsiz ve her seferinde aynı sonuçla çalışır. Gerçek servisin tanıma kalitesi ve gerçek hata durumları ayrıca elle denenmelidir.

## 7. Sınırlamalar

- Kalori değerleri ortalamadır; gerçek ürünün markası, boyutu ve pişirme yöntemi sonucu değiştirir.
- Görüntü tanıma hatalı olabilir (yanlış ad, kaçırılan malzeme, yanlış miktar). Bu nedenle tahminler kullanıcı onayı olmadan stoğa yazılmaz.
- Gemini ücretsiz katmanı kota ve hız sınırına tabidir; servis yoğunken cevap gecikebilir.
- Yeni eklenen adetli malzemelerin gramajı bilinmez; kullanıcı düzenleme ekranından girmelidir.
- Uygulama tek kullanıcılı ve yereldir; kullanıcı hesabı ve yayına alma ayarları yoktur.

## 8. Gelecekte yapılabilecekler

- **Dolap içi fotoğraf:** Buzdolabı rafları gibi kalabalık ve kısmen kapalı görüntülerde tanıma; birden fazla fotoğrafı birleştirme.
- **Son kullanma tarihi takibi:** Stok kalemine tarih eklemek, yaklaşan ürünleri uyarmak ve önce onları kullanan tarifleri öne çıkarmak.
- **Alışveriş listesi:** Seçilen tariflerin eksiklerini tek listede toplamak, aynı malzemeleri birleştirmek.
- **Tarif kaynağı:** Tarifleri kullanıcıların eklemesi veya açık bir tarif veritabanından içe aktarma.
- **Porsiyon ayarı:** Tarif miktarlarını kişi sayısına göre ölçeklemek.
