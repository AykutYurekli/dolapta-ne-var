# Görüntü hazırlama (OpenCV): yüklenen fotoğrafı okur, küçültür, JPEG'e çevirir.
# Önemli fonksiyonlar: fotografi_hazirla, heic_mi, genislige_kucult (tarif fotoğrafları için).
# Amaç: Gemini'ye küçük ve standart bir JPEG göndermek (hızlı yükleme, düşük kota kullanımı).
# Telefondan gelen 5-10 MB'lık fotoğraflar da burada 1024 piksele küçülür.
import cv2
import numpy as np

EN_UZUN_KENAR = 1024   # piksel
JPEG_KALITESI = 85     # 0-100 arası; 85 hem net hem küçük
EN_BUYUK_DOSYA_MB = 20   # telefon fotoğrafları genelde 3-10 MB; 20 MB üstü reddedilir

# HEIC/HEIF dosyalarının 5-12. baytlarında "ftyp" + bu türlerden biri yazar.
HEIC_TURLERI = [b'heic', b'heix', b'hevc', b'hevx', b'heim', b'heis', b'mif1', b'msf1']

HEIC_MESAJI = (
    'Bu fotoğraf HEIC formatında (iPhone varsayılanı) ve okunamadı. '
    'Çözüm: fotoğrafı bu sayfadaki düğmeyle kamerayla doğrudan çek, '
    'ya da iPhone\'da Ayarlar > Kamera > Formatlar > "En Uyumlu" seçeneğini seçip tekrar dene.'
)


def heic_mi(dosya_baytlari):
    """Dosya iPhone'un HEIC/HEIF formatındaysa True döndürür (dosyanın baş baytlarına bakar)."""
    if len(dosya_baytlari) < 12:
        return False
    if dosya_baytlari[4:8] != b'ftyp':
        return False
    return dosya_baytlari[8:12] in HEIC_TURLERI


def fotografi_hazirla(dosya_baytlari):
    """Fotoğraf baytlarını okur, uzun kenarı en fazla 1024 piksele küçültür, JPEG baytı döndürür.

    Fotoğraf okunamazsa (bozuk dosya, resim olmayan dosya, HEIC, çok büyük dosya) ValueError fırlatır.
    """
    if not dosya_baytlari:
        raise ValueError('Fotoğraf dosyası boş. Lütfen bir fotoğraf seç.')

    # 0. Çok büyük dosyaları baştan reddet (hafızayı doldurmasın).
    boyut_mb = len(dosya_baytlari) / (1024 * 1024)
    if boyut_mb > EN_BUYUK_DOSYA_MB:
        raise ValueError(
            f'Fotoğraf çok büyük ({boyut_mb:.0f} MB). En fazla {EN_BUYUK_DOSYA_MB} MB yükleyebilirsin.'
        )

    # 1. Baytları numpy dizisine çevir: OpenCV bayt dizisiyle çalışır.
    bayt_dizisi = np.frombuffer(dosya_baytlari, dtype=np.uint8)

    # 2. Diziyi resme çöz (JPG, PNG vb.). Çözülemezse OpenCV None döndürür.
    #    IMREAD_COLOR telefonun EXIF yön bilgisini de uygular: dik çekilen fotoğraf yan dönmez.
    resim = cv2.imdecode(bayt_dizisi, cv2.IMREAD_COLOR)
    if resim is None:
        if heic_mi(dosya_baytlari):
            raise ValueError(HEIC_MESAJI)
        raise ValueError('Fotoğraf okunamadı. Lütfen JPG veya PNG bir fotoğraf yükle.')

    # 3. Boyutları al: resim.shape = (yükseklik, genişlik, renk kanalı)
    yukseklik = resim.shape[0]
    genislik = resim.shape[1]
    uzun_kenar = max(yukseklik, genislik)

    # 4. Uzun kenar 1024'ten büyükse oranı koruyarak küçült.
    #    Örn. 3000x2000 -> oran 1024/3000 -> 1024x683
    if uzun_kenar > EN_UZUN_KENAR:
        oran = EN_UZUN_KENAR / uzun_kenar
        yeni_genislik = round(genislik * oran)
        yeni_yukseklik = round(yukseklik * oran)
        # INTER_AREA küçültmede en düzgün sonucu veren yöntemdir.
        resim = cv2.resize(resim, (yeni_genislik, yeni_yukseklik), interpolation=cv2.INTER_AREA)

    # 5. Resmi JPEG formatında baytlara geri kodla.
    basarili, kodlanmis = cv2.imencode('.jpg', resim, [cv2.IMWRITE_JPEG_QUALITY, JPEG_KALITESI])
    if not basarili:
        raise ValueError('Fotoğraf JPEG formatına çevrilemedi.')

    # 6. numpy dizisini düz bayt dizisine çevirip döndür.
    return kodlanmis.tobytes()


def genislige_kucult(dosya_baytlari, en_fazla_genislik=800):
    """Fotoğrafı genişliği en fazla 800 piksel olacak şekilde küçültür, JPEG baytı döndürür.

    Tarif fotoğrafları için kullanılır. Okunamayan dosyada (örn. SVG çizim) ValueError fırlatır.
    """
    bayt_dizisi = np.frombuffer(dosya_baytlari, dtype=np.uint8)
    resim = cv2.imdecode(bayt_dizisi, cv2.IMREAD_COLOR)
    if resim is None:
        raise ValueError('Fotoğraf okunamadı (JPG/PNG değil).')

    yukseklik = resim.shape[0]
    genislik = resim.shape[1]
    if genislik > en_fazla_genislik:
        oran = en_fazla_genislik / genislik
        yeni_yukseklik = round(yukseklik * oran)
        resim = cv2.resize(resim, (en_fazla_genislik, yeni_yukseklik), interpolation=cv2.INTER_AREA)

    basarili, kodlanmis = cv2.imencode('.jpg', resim, [cv2.IMWRITE_JPEG_QUALITY, JPEG_KALITESI])
    if not basarili:
        raise ValueError('Fotoğraf JPEG formatına çevrilemedi.')
    return kodlanmis.tobytes()
