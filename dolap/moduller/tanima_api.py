# Gemini bağlantısı ve görüntü tanıma: fotoğrafı Google Gemini'ye gönderir, malzeme listesini JSON olarak alır.
# Önemli fonksiyonlar: gemini_cagir (ortak API çağrısı; tarif_onerisi.py de kullanır),
# malzemeleri_tani (fotoğraftan malzeme) ve cevabi_ayristir (JSON'u listeye çevirir).
# Hata olursa uygulama çökmez; TanimaHatasi fırlatılır ve kullanıcıya Türkçe mesaj gösterilir.
# Gerçek hata ve isteğin süresi terminale yazdırılır: terminal_yaz fonksiyonu.
# İstek en fazla ZAMAN_ASIMI_SANIYE bekler; model en düşük düşünme seviyesinde çalışır.
# Ana model 503/504 (servis meşgul / geçit zaman aşımı) verirse yedek modelle BİR kez daha denenir.
import json
import os
import time

from google import genai
from google.genai import types

# GEMINI_MODEL ortam değişkeni yoksa bu model kullanılır.
# Aralık 2026'da Gemini dokümanlarında kararlı, ücretsiz katmanda, görsel girişli en yeni flash model.
VARSAYILAN_MODEL = 'gemini-3.8-flash'

# GEMINI_YEDEK_MODEL ortam değişkeni yoksa bu yedek model kullanılır.
# client.models.list() ile anahtarla erişilebildiği doğrulandı; ücretsiz katmanda, görsel girişli, hafif model.
VARSAYILAN_YEDEK_MODEL = 'gemini-3.5-flash-lite'

# Bu HTTP kodlarında yedek modele geçilir: 503 = servis meşgul, 504 = sunucu tarafında zaman aşımı.
YEDEGE_GECILEN_KODLAR = [503, 504]

# İstek bu kadar saniyede cevap gelmezse iptal edilir.
ZAMAN_ASIMI_SANIYE = 20

HATA_MESAJI = 'Görüntü tanıma şu an kullanılamıyor, malzemeleri elle ekleyebilirsin.'
ZAMAN_ASIMI_MESAJI = (f'Görüntü tanıma {ZAMAN_ASIMI_SANIYE} saniyede cevap vermedi. '
                      'Biraz sonra tekrar deneyebilir ya da malzemeleri elle ekleyebilirsin.')

PROMPT = """Bu fotoğraf bir mutfak tezgâhı veya buzdolabı. Fotoğraftaki YİYECEK malzemelerini listele.
Kurallar:
- Sadece yiyecek malzemelerini say. Tabak, bıçak, kap gibi eşyaları yazma.
- Malzeme adlarını Türkçe, küçük harfle ve tekil yaz (örn. "domates", "yumurta", "soğan").
- Tane tane sayılabilenleri (domates, yumurta, soğan) "adet" birimiyle, sayısını vererek yaz.
- Sayılamayanları (peynir, un, pirinç, yağ) tahmini ağırlıklarıyla "gram" birimiyle yaz.
- Emin olmadığın malzemeyi yazma."""

# Modelden beklediğimiz JSON şeması: [{"ad": "soğan", "miktar": 1, "birim": "adet"}, ...]
CEVAP_SEMASI = {
    'type': 'ARRAY',
    'items': {
        'type': 'OBJECT',
        'properties': {
            'ad': {'type': 'STRING'},
            'miktar': {'type': 'NUMBER'},
            'birim': {'type': 'STRING', 'enum': ['adet', 'gram']},
        },
        'required': ['ad', 'miktar', 'birim'],
    },
}


class TanimaHatasi(Exception):
    """Görüntü tanıma yapılamadığında fırlatılır. Mesajı kullanıcıya gösterilebilir."""

    def __init__(self, mesaj=HATA_MESAJI):
        super().__init__(mesaj)


def terminal_yaz(mesaj, baslik='Görüntü tanıma'):
    """Gerçek hata sebebini ve istek süresini runserver'ın terminaline yazar (kullanıcı ekranda görmez)."""
    print(f'[{baslik}] ' + mesaj)


def zaman_asimi_mi(hata):
    """Hata bir zaman aşımı mı? (ReadTimeout, ConnectTimeout gibi adların hepsinde 'Timeout' geçer.)"""
    return 'Timeout' in type(hata).__name__


def dusunme_seviyesi(model):
    """Modelin desteklediği en düşük düşünme seviyesi: flash-lite ise minimal, değilse low.

    Malzeme saymak için uzun düşünmeye gerek yok; düşük seviye cevabı hızlandırır.
    """
    if 'flash-lite' in model:
        return types.ThinkingLevel.MINIMAL
    return types.ThinkingLevel.LOW


def yedege_gecilmeli_mi(hata):
    """Hata 503 veya 504 mü? (Gemini hatalarında HTTP kodu 'code' alanındadır.)"""
    kod = getattr(hata, 'code', None)
    return kod in YEDEGE_GECILEN_KODLAR


def anahtar_var_mi():
    """GEMINI_API_KEY tanımlı mı? (Sayfada önceden uyarı göstermek için.)"""
    return os.environ.get('GEMINI_API_KEY', '').strip() != ''


def model_adi():
    """Kullanılacak model adı: GEMINI_MODEL varsa o, yoksa varsayılan."""
    ad = os.environ.get('GEMINI_MODEL', '').strip()
    if ad == '':
        return VARSAYILAN_MODEL
    return ad


def yedek_model_adi():
    """Yedek model adı: GEMINI_YEDEK_MODEL varsa o, yoksa varsayılan yedek."""
    ad = os.environ.get('GEMINI_YEDEK_MODEL', '').strip()
    if ad == '':
        return VARSAYILAN_YEDEK_MODEL
    return ad


def cevabi_ayristir(metin):
    """Modelin JSON metnini [{'ad', 'miktar', 'birim'}, ...] listesine çevirir.

    JSON bozuksa veya liste değilse TanimaHatasi fırlatır. Hatalı tek tek satırlar atlanır.
    """
    if not metin:
        raise TanimaHatasi()
    try:
        veri = json.loads(metin)
    except json.JSONDecodeError:
        raise TanimaHatasi()
    if not isinstance(veri, list):
        raise TanimaHatasi()

    malzemeler = []
    for oge in veri:
        if not isinstance(oge, dict):
            continue
        ad = str(oge.get('ad', '')).strip()
        birim = oge.get('birim')
        try:
            miktar = float(oge.get('miktar'))
        except (TypeError, ValueError):
            continue
        if ad == '' or miktar <= 0 or birim not in ('adet', 'gram'):
            continue
        malzemeler.append({'ad': ad, 'miktar': miktar, 'birim': birim})
    return malzemeler


def prompt_olustur(bilinen_adlar):
    """Temel prompt'a veritabanındaki malzeme adlarını ekler (model aynı adları kullansın diye)."""
    if not bilinen_adlar:
        return PROMPT
    liste = ', '.join(bilinen_adlar)
    return (PROMPT + '\n'
            + '- Bilinen malzeme adları: ' + liste + '\n'
            + '- Fotoğraftaki malzeme bu listedekilerden birine uyuyorsa listedeki adı AYNEN kullan '
              '(örn. "yeşil biber" yerine "biber", "kuru soğan" yerine "soğan"). '
              'Listede olmayan malzemeler için kendi Türkçe adını yaz.')


def _modele_sor(anahtar, model, icerik, sema, baslik):
    """Tek bir modele tek bir istek gönderir, cevap metnini döndürür. Süreyi ve hatayı terminale yazar.

    icerik: modele gidecek parçalar (fotoğraf, metin); sema: beklenen JSON şeması.
    """
    baglanti_ayarlari = types.HttpOptions(
        timeout=ZAMAN_ASIMI_SANIYE * 1000,                       # milisaniye cinsinden
        retry_options=types.HttpRetryOptions(attempts=1),        # 1 deneme = paketin kendi tekrarı yok
    )
    baslangic = time.perf_counter()   # süre ölçümü başlasın
    try:
        istemci = genai.Client(api_key=anahtar, http_options=baglanti_ayarlari)
        cevap = istemci.models.generate_content(
            model=model,
            contents=icerik,
            config=types.GenerateContentConfig(
                response_mime_type='application/json',
                response_schema=sema,
                thinking_config=types.ThinkingConfig(thinking_level=dusunme_seviyesi(model)),
            ),
        )
        metin = cevap.text
    except Exception as hata:
        sure = time.perf_counter() - baslangic
        terminal_yaz(f'HATA - Model: {model} | {sure:.1f} saniye sonra | {type(hata).__name__}: {hata}', baslik)
        raise

    sure = time.perf_counter() - baslangic
    terminal_yaz(f'Cevap veren model: {model} | istek {sure:.1f} saniye sürdü.', baslik)
    return metin


def _tanima_hatasina_cevir(hata, hata_mesaji, zaman_asimi_mesaji):
    """Gerçek hatayı kullanıcıya gösterilecek Türkçe TanimaHatasi'na çevirir."""
    if zaman_asimi_mi(hata):
        return TanimaHatasi(zaman_asimi_mesaji)
    return TanimaHatasi(hata_mesaji)


def gemini_cagir(icerik, sema, baslik='Görüntü tanıma', hata_mesaji=HATA_MESAJI,
                 zaman_asimi_mesaji=ZAMAN_ASIMI_MESAJI):
    """Gemini'ye istek gönderir ve cevabın JSON METNİNİ döndürür (ayrıştırma çağıranın işidir).

    Ana model 503/504 verirse yedek modelle bir kez daha dener.
    Anahtar yoksa veya ağ/servis hatası olursa, kullanıcıya gösterilecek mesajla TanimaHatasi fırlatır.
    baslik: terminalde satırın başına yazılır ([Görüntü tanıma], [Tarif önerisi]).
    """
    anahtar = os.environ.get('GEMINI_API_KEY', '').strip()
    if anahtar == '':
        terminal_yaz('HATA - GEMINI_API_KEY tanımlı değil. .env dosyasını kontrol et.', baslik)
        raise TanimaHatasi(hata_mesaji)

    ana_model = model_adi()
    yedek_model = yedek_model_adi()

    try:
        return _modele_sor(anahtar, ana_model, icerik, sema, baslik)
    except Exception as hata:
        # Ağ kopukluğu, geçersiz anahtar, kota dolması, zaman aşımı... hepsi buraya düşer.
        if not yedege_gecilmeli_mi(hata) or yedek_model == ana_model:
            raise _tanima_hatasina_cevir(hata, hata_mesaji, zaman_asimi_mesaji)

        # 503/504: ana model şu an meşgul, yedek modelle bir kez daha dene.
        terminal_yaz(f'{ana_model} {hata.code} verdi, yedek model {yedek_model} ile bir kez daha deneniyor.',
                     baslik)
        try:
            return _modele_sor(anahtar, yedek_model, icerik, sema, baslik)
        except Exception as yedek_hatasi:
            raise _tanima_hatasina_cevir(yedek_hatasi, hata_mesaji, zaman_asimi_mesaji)


def malzemeleri_tani(jpeg_baytlari, bilinen_adlar=None):
    """JPEG fotoğrafı Gemini'ye gönderir, tanınan malzemelerin listesini döndürür.

    bilinen_adlar: veritabanındaki malzeme adları; model uyan malzemelerde bu adları kullanır.
    Anahtar yoksa, ağ/servis hatası olursa veya cevap JSON değilse TanimaHatasi fırlatır.
    """
    icerik = [
        types.Part.from_bytes(data=jpeg_baytlari, mime_type='image/jpeg'),
        prompt_olustur(bilinen_adlar),
    ]
    metin = gemini_cagir(icerik, CEVAP_SEMASI)

    try:
        return cevabi_ayristir(metin)
    except TanimaHatasi:
        terminal_yaz(f'HATA - Cevap JSON olarak okunamadı. Gelen cevap: {str(metin)[:500]}')
        raise
