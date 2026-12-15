# Görüntü hazırlama (OpenCV): yüklenen fotoğrafı okur, küçültür, JPEG'e çevirir.
# Önemli fonksiyon: fotografi_hazirla.
# Amaç: Gemini'ye küçük ve standart bir JPEG göndermek (hızlı yükleme, düşük kota kullanımı).
import cv2
import numpy as np

EN_UZUN_KENAR = 1024   # piksel
JPEG_KALITESI = 85     # 0-100 arası; 85 hem net hem küçük


def fotografi_hazirla(dosya_baytlari):
    """Fotoğraf baytlarını okur, uzun kenarı en fazla 1024 piksele küçültür, JPEG baytı döndürür.

    Fotoğraf okunamazsa (bozuk dosya, resim olmayan dosya) ValueError fırlatır.
    """
    if not dosya_baytlari:
        raise ValueError('Fotoğraf dosyası boş. Lütfen bir fotoğraf seç.')

    # 1. Baytları numpy dizisine çevir: OpenCV bayt dizisiyle çalışır.
    bayt_dizisi = np.frombuffer(dosya_baytlari, dtype=np.uint8)

    # 2. Diziyi resme çöz (JPG, PNG vb.). Çözülemezse OpenCV None döndürür.
    resim = cv2.imdecode(bayt_dizisi, cv2.IMREAD_COLOR)
    if resim is None:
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
