# Dolapta Ne Var? — Akıllı Mutfak Asistanı

Bu dosya, bu projede çalışan yapay zekâ asistanı (Claude) için kalıcı kurallardır. Her oturumda önce bu dosyayı, sonra `PLAN.md` dosyasını oku.

## Projenin amacı

Mühendislikte Bilgisayar Uygulamaları (MBU) dersi için dönem projesi. Kullanıcı mutfak tezgâhının (ileride belki dolabın) fotoğrafını yükler, uygulama malzemeleri tanır, kullanıcı onaylayınca stoğa ekler. Stoktaki malzemelere göre tarif önerir. Eksik malzemesi olan tarifler için "2 adet yumurta alırsan Menemen yapabilirsin" gibi öneri verir. "Yemeği yaptım" denince kullanılan malzemeleri stoktan düşer. Malzemelerin tahmini kalorisini gösterir.

Öğrenci (Aykut) kodu sunumda anlatacak. Bu yüzden **sadelik, akıllılıktan önemlidir.**

## Teknoloji kararları (değiştirme)

| Konu | Karar |
|---|---|
| Web | Django (tek uygulama: `dolap`, proje adı: `mutfak`) |
| Veritabanı | SQLite (Django varsayılanı) |
| Fotoğraf hazırlama | OpenCV (`opencv-python`) |
| Görüntü tanıma | Google Gemini API, `google-genai` paketi |
| API anahtarı | `GEMINI_API_KEY` ortam değişkeni, `.env` dosyasından `python-dotenv` ile okunur |
| Model adı | `GEMINI_MODEL` ortam değişkeni; yoksa koddaki varsayılan. Varsayılanı yazmadan önce https://ai.google.dev/gemini-api/docs/models adresinden güncel, ücretsiz katmanda çalışan bir "flash" modelini kontrol et. |
| Arayüz | Django şablonları + sade CSS (tek `style.css`). JavaScript framework yok. Gerekirse en fazla birkaç satır düz JS. |
| Testler | Django'nun kendi test aracı (`python manage.py test`); kapsam ölçümü `coverage` ile |

Ek paket ekleme. Gerçekten gerekirse önce kullanıcıya sor ve `requirements.txt` dosyasını güncelle.

İstisna (kullanıcı onayladı): `qrcode`, ana sayfadaki "Telefonunla aç" QR kodu için. Sadece SVG çıktısı kullanılır; Pillow eklenmez.

İstisna (kullanıcı onayladı): `pandas` ve `matplotlib`, İstatistik sayfası için. `pandas` yalnızca `moduller/istatistik.py`, `matplotlib` yalnızca `moduller/grafikler.py` içinde kullanılır; grafikler Agg backend ile bellekte üretilir, dosyaya yazılmaz. (`matplotlib` kendi bağımlılığı olarak Pillow kurar; kodda Pillow kullanılmaz.)

İstisna (kullanıcı onayladı): `coverage`, test kapsamını ölçmek için. Uygulama kodu kullanmaz; ayarı `.coveragerc` içinde, HTML raporu `htmlcov/` klasörüne yazılır (commit edilmez).

## Klasör yapısı (hedef)

```
dolapta-ne-var/
├── CLAUDE.md
├── PLAN.md
├── README.md
├── requirements.txt
├── .env.example          # GEMINI_API_KEY=buraya_anahtar
├── .gitignore            # venv/, db.sqlite3, .env, __pycache__/, media/
├── manage.py
├── mutfak/               # Django proje ayarları
├── dolap/                # Django uygulaması
│   ├── models.py         # Malzeme, StokKalemi, Tarif, TarifMalzemesi, AlisverisKalemi
│   ├── views.py          # Sadece istek al, modülü çağır, şablon döndür
│   ├── forms.py
│   ├── urls.py
│   ├── admin.py
│   ├── templates/dolap/
│   ├── static/dolap/style.css
│   ├── fixtures/demo.json        # Demo malzemeler ve tarifler
│   ├── tests.py
│   └── moduller/                 # İş mantığı burada
│       ├── __init__.py
│       ├── birimler.py           # adet <-> gram dönüşümü
│       ├── stok.py               # stok ekle / düzenle / sil / düş
│       ├── kalori.py             # kcal hesabı
│       ├── tarif_eslestirme.py   # tarif - stok karşılaştırması
│       ├── alisveris_listesi.py  # alışveriş listesi: ekle (topla) / işaretle / dolaba ekle
│       ├── goruntu_isleme.py     # OpenCV: oku, boyutlandır, JPEG'e çevir
│       └── tanima_api.py         # Gemini çağrısı ve cevabı ayrıştırma
└── docs/
    ├── rapor.md
    └── sunum_taslagi.md
```

## Veri modeli (özet)

- **Malzeme**: `ad` (benzersiz, küçük harf), `varsayilan_birim` ("adet" veya "gram"), `adet_gram` (1 adetin ortalama gramı, örn. yumurta 50), `kalori_100g` (100 g başına kcal).
- **StokKalemi**: `malzeme` (Malzeme'ye bağlı, malzeme başına tek kayıt), `miktar` (ondalıklı sayı), `birim` ("adet" / "gram").
- **Tarif**: `ad`, `aciklama`, `yapilis`.
- **TarifMalzemesi**: `tarif`, `malzeme`, `miktar`, `birim`.
- **AlisverisKalemi**: `malzeme` (malzeme başına tek satır), `miktar`, `birim`, `alindi`, `eklenme_tarihi`.

Kural: Adet ile gram karşılaştırılacaksa **her zaman** `birimler.py` içindeki fonksiyonla gramaja çevir. Başka yerde dönüşüm yazma.

## Kod kuralları

1. **Okunabilirlik önce gelir.** Temel Python bilen bir öğrenci her fonksiyonu sunumda açıklayabilmeli. Kısa fonksiyonlar, açık `for` döngüleri, `if` blokları. Karmaşık list comprehension, decorator zinciri, metaclass, sinyal, class-based view kullanma. Django view'ları fonksiyon tabanlı olsun.
2. **Türkçe isimler.** Değişken, fonksiyon, model ve şablon adları Türkçe ve ASCII olsun (`malzeme_adi`, `stoktan_dus`, `eksikleri_bul`). Türkçe karakter (ç, ş, ğ, ı, ö, ü) sadece arayüz metinlerinde ve yorumlarda kullanılır. Django/Python'un kendi isimleri (`request`, `render`, `objects`) olduğu gibi kalır.
3. **İş mantığı `dolap/moduller/` içinde.** `views.py` sadece formu okur, modül fonksiyonunu çağırır, sonucu şablona verir. Modüller mümkün olduğunca saf Python olsun ki test etmesi ve anlatması kolay olsun.
4. **Her modülün başında** 2–4 satırlık Türkçe açıklama yorumu olsun: bu modül ne yapar, hangi fonksiyonlar önemli.
5. **Her fonksiyonun** kısa bir Türkçe docstring'i olsun.
6. **Arayüz Türkçe, sade, büyük yazılı.** Sunumda projeksiyonda okunacak. Üstte sabit menü: Ana sayfa, Dolabım, Tarifler, Fotoğrafla Ekle, Alışveriş listem, İstatistik (aktif sayfa vurgulanır). Tema renkleri `style.css` başındaki `:root` değişkenlerindedir; yazı tipi (Nunito) `static/dolap/fonts/` içinden yüklenir, internet gerekmez. Başarı/hata mesajları için Django `messages` kullan.
7. **Hata durumunda çökme.** API anahtarı yoksa veya Gemini hata verirse kullanıcıya Türkçe ve anlaşılır bir mesaj göster, elle ekleme çalışmaya devam etsin.
8. **Gizli bilgi koda yazılmaz.** API anahtarı sadece `.env` içinde. `.env` asla commit edilmez; `.env.example` edilir.
9. **Stoktan düşme atomik olsun.** Önce tüm malzemeler kontrol edilir. Biri bile yetersizse hiçbir şey düşülmez ve eksikler gösterilir. Kayıt `transaction.atomic()` içinde yapılır.
10. **Miktarlar** ekranda okunaklı yazılsın: tam sayıysa ondalıksız (`2 adet`), değilse tek ondalık (`150.5 g`).

## Çalışma şekli (Claude için)

- Kullanıcı `PLAN.md` içindeki bir fazın promptunu yapıştırdığında **sadece o fazı** yap. Sonraki fazlara ait kodu önceden yazma.
- Bir fazı bitirince **dur** ve kullanıcıya Türkçe kısa bir özet ver:
  1. Hangi dosyaları oluşturdun / değiştirdin,
  2. Kullanıcının çalıştırması gereken komutlar (migrate, loaddata, runserver, test),
  3. Tarayıcıda neyi kontrol etmesi gerektiği,
  4. O fazın "Bitti sayılır" listesinden hangilerini senin doğruladığın, hangilerini kullanıcının kontrol etmesi gerektiği,
  5. Önerilen commit mesajı (örn. `Faz 1: stok yönetimi`).
- Testleri yazdıysan çalıştır ve sonucunu dürüstçe yaz. Geçmeyen test varsa söyle.
- Kullanıcı Windows'ta olabilir: komutları hem Windows (`venv\Scripts\activate`) hem Mac/Linux (`source venv/bin/activate`) için ver.
- Emin olmadığın bir tasarım kararı varsa (yeni paket, model değişikliği, şartnameden sapma) önce kullanıcıya sor.
- Git: commit/push'u kullanıcı yapar. Sen sadece commit mesajı öner.
