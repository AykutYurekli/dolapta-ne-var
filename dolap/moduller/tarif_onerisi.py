# Yapay zekâdan tarif önerisi: stoktaki malzemeleri miktarlarıyla Gemini'ye gönderir, 3 Türkçe tarif ister.
# Önemli fonksiyonlar: tarif_oner (Gemini'ye sorar), cevabi_ayristir (JSON'u kontrol eder, listede olmayan
# malzemeleri atar), onerileri_hazirla (kartlar için stokta var / eksik ayrımı), tarife_kaydet (normal Tarif yapar).
# API çağrısı tanima_api.gemini_cagir ile yapılır: yedek model, zaman aşımı ve terminal_yaz oradan gelir.
import json

from django.db import transaction

from ..models import KATEGORI_SECENEKLERI, Malzeme, Tarif, TarifMalzemesi, ad_duzenle, ad_gorunumu
from . import birimler, emoji, malzeme_listesi, tanima_api, tarif_eslestirme

ONERI_SAYISI = 3
OTURUM_ANAHTARI = 'yapay_zeka_onerileri'   # öneriler sayfalar arasında oturumda (session) tutulur
TERMINAL_BASLIGI = 'Tarif önerisi'

HATA_MESAJI = 'Yapay zekâ şu an tarif öneremiyor. Biraz sonra tekrar dene; kayıtlı tarifler çalışmaya devam ediyor.'
ZAMAN_ASIMI_MESAJI = (f'Yapay zekâ {tanima_api.ZAMAN_ASIMI_SANIYE} saniyede cevap vermedi. '
                      'Biraz sonra tekrar deneyebilirsin.')
BOS_CEVAP_MESAJI = 'Yapay zekâ malzeme listemizle uyumlu bir tarif öneremedi. Bir kez daha dene.'

# Her evde olan bu malzemeler tarife yazılmaz (demo tariflerinde de yoktur); yoksa hep "eksik" görünürlerdi.
HER_EVDE_OLANLAR = ['tuz', 'su', 'karabiber']

PROMPT = """Sen Türk ev yemeklerini iyi bilen bir aşçısın. Dolabımdaki malzemeleri aşağıda miktarlarıyla yazdım.
Bu malzemeleri olabildiğince kullanan 3 farklı yemek tarifi öner.
Kurallar:
- Tarif adları ve yapılış Türkçe olsun. Gerçekten yapılan, bilinen ev yemekleri öner.
- Malzemelerin çoğu dolabımdakilerden olsun; dışarıdan en fazla 3 malzeme alınması gereksin.
- Malzeme adlarını SADECE aşağıdaki "Kullanılabilecek malzemeler" listesinden, yazıldığı gibi seç.
  Listede olmayan malzemeyi hiç yazma.
- Miktarı, listede parantez içinde yazan birimle ver (adet veya gram). Tarif 2 kişilik olsun.
- kullanilan_malzemeler: dolabımda olan ve bu tarifte kullanılanlar.
- stokta_olmayan_malzemeler: dolabımda olmayan ya da yetmeyen, alınması gerekenler.
- Tuz, su ve karabiberi malzeme olarak yazma (yapılışta geçebilir).
- yapilis: 3-6 kısa adım, her adım tek cümle.
- sure_dakika: hazırlık ve pişirme dahil toplam süre.
- Zaten bildiğim şu tarifleri önerme: {bilinen_tarifler}

Dolabımdakiler:
{stok_satirlari}

Kullanılabilecek malzemeler (birimleriyle):
{malzeme_listesi}"""

# Kategori değerleri modeldeki seçeneklerden gelir (kahvalti, corba, ana_yemek, ...)
KATEGORI_DEGERLERI = []
for _deger, _yazi in KATEGORI_SECENEKLERI:
    KATEGORI_DEGERLERI.append(_deger)

# Malzeme satırının şeması: {"ad": "domates", "miktar": 2, "birim": "adet"}
MALZEME_SEMASI = {
    'type': 'OBJECT',
    'properties': {
        'ad': {'type': 'STRING'},
        'miktar': {'type': 'NUMBER'},
        'birim': {'type': 'STRING', 'enum': ['adet', 'gram']},
    },
    'required': ['ad', 'miktar', 'birim'],
}

# Modelden beklenen cevap: 3 tariflik liste
CEVAP_SEMASI = {
    'type': 'ARRAY',
    'items': {
        'type': 'OBJECT',
        'properties': {
            'ad': {'type': 'STRING'},
            'kategori': {'type': 'STRING', 'enum': KATEGORI_DEGERLERI},
            'kullanilan_malzemeler': {'type': 'ARRAY', 'items': MALZEME_SEMASI},
            'stokta_olmayan_malzemeler': {'type': 'ARRAY', 'items': MALZEME_SEMASI},
            'yapilis': {'type': 'ARRAY', 'items': {'type': 'STRING'}},
            'sure_dakika': {'type': 'INTEGER'},
        },
        'required': ['ad', 'kategori', 'kullanilan_malzemeler', 'stokta_olmayan_malzemeler',
                     'yapilis', 'sure_dakika'],
    },
}


def prompt_olustur(stok_kalemleri, malzemeler, bilinen_tarifler):
    """Prompt'u doldurur: stok satırları ("- domates: 3 adet"), malzeme listesi ve kayıtlı tarif adları."""
    stok_satirlari = []
    for kalem in stok_kalemleri:
        stok_satirlari.append(f'- {kalem.malzeme.ad}: {birimler.miktar_yazisi(kalem.miktar, kalem.birim)}')

    liste = []
    for malzeme in malzemeler:
        liste.append(f'{malzeme.ad} ({malzeme.varsayilan_birim})')

    return PROMPT.format(
        bilinen_tarifler=', '.join(bilinen_tarifler),
        stok_satirlari='\n'.join(stok_satirlari),
        malzeme_listesi=', '.join(liste),
    )


def _malzeme_satiri(oge):
    """Tek malzeme satırını kontrol eder. Uygunsa {'ad', 'miktar', 'birim'}, değilse None döndürür.

    Uygun değil sayılanlar: listede olmayan ad, tuz/su/karabiber, sayı olmayan ya da sıfır miktar, bilinmeyen birim,
    1 adedinin gramı bilinmeyen malzemede "adet" birimi (stokla karşılaştırılamazdı).
    """
    if not isinstance(oge, dict):
        return None
    malzeme = malzeme_listesi.malzeme_bul(str(oge.get('ad', '')))   # "sogan" da "Soğan" da bulunur
    if malzeme is None:
        tanima_api.terminal_yaz(f'Listede olmayan malzeme atıldı: {oge.get("ad")}', TERMINAL_BASLIGI)
        return None
    if malzeme.ad in HER_EVDE_OLANLAR:
        return None

    birim = oge.get('birim')
    try:
        miktar = float(oge.get('miktar'))
    except (TypeError, ValueError):
        return None
    if miktar <= 0 or birim not in ('adet', 'gram'):
        return None
    if birim == 'adet' and malzeme.adet_gram <= 0:
        return None
    return {'ad': malzeme.ad, 'miktar': miktar, 'birim': birim}


def _tarif_ogesi(oge):
    """Tek tarifi kontrol eder. Uygunsa sade bir sözlük, değilse (adı ya da malzemesi yoksa) None döndürür.

    Modelin "kullanılan / stokta olmayan" ayrımı birleştirilir: hangisinin gerçekten stokta olduğuna
    sonra gerçek stokla bakılır (onerileri_hazirla). Aynı malzeme iki kez gelirse ilki kalır.
    """
    if not isinstance(oge, dict):
        return None
    ad = str(oge.get('ad', '')).strip()[:100]
    if ad == '':
        return None

    kategori = oge.get('kategori')
    if kategori not in KATEGORI_DEGERLERI:
        kategori = 'ana_yemek'

    ham_malzemeler = []
    for alan in ('kullanilan_malzemeler', 'stokta_olmayan_malzemeler'):
        if isinstance(oge.get(alan), list):
            ham_malzemeler = ham_malzemeler + oge[alan]

    malzemeler = []
    gorulen_adlar = []
    for ham in ham_malzemeler:
        satir = _malzeme_satiri(ham)
        if satir is None or satir['ad'] in gorulen_adlar:
            continue
        gorulen_adlar.append(satir['ad'])
        malzemeler.append(satir)
    if len(malzemeler) == 0:
        return None

    yapilis = []
    if isinstance(oge.get('yapilis'), list):
        for adim in oge['yapilis']:
            adim = str(adim).strip()
            if adim != '':
                yapilis.append(adim)

    try:
        sure = max(int(oge.get('sure_dakika')), 0)
    except (TypeError, ValueError):
        sure = 0

    return {'ad': ad, 'kategori': kategori, 'malzemeler': malzemeler, 'yapilis': yapilis, 'sure_dakika': sure}


def cevabi_ayristir(metin):
    """Modelin JSON metnini en fazla 3 tariflik listeye çevirir. JSON bozuksa TanimaHatasi fırlatır."""
    try:
        veri = json.loads(metin or '')
    except json.JSONDecodeError:
        raise tanima_api.TanimaHatasi(HATA_MESAJI)
    if not isinstance(veri, list):
        raise tanima_api.TanimaHatasi(HATA_MESAJI)

    oneriler = []
    for oge in veri:
        tarif = _tarif_ogesi(oge)
        if tarif is not None:
            oneriler.append(tarif)
    return oneriler[:ONERI_SAYISI]


def tarif_oner(stok_kalemleri):
    """Stoğu Gemini'ye gönderir ve kontrol edilmiş tarif önerilerini döndürür.

    Anahtar yoksa, servis hata verirse, cevap bozuksa ya da hiç uygun tarif çıkmazsa
    kullanıcıya gösterilecek Türkçe mesajla TanimaHatasi fırlatır.
    """
    bilinen_tarifler = []
    for tarif in Tarif.objects.order_by('ad'):
        bilinen_tarifler.append(tarif.ad)
    prompt = prompt_olustur(stok_kalemleri, Malzeme.objects.order_by('ad'), bilinen_tarifler)

    metin = tanima_api.gemini_cagir([prompt], CEVAP_SEMASI, TERMINAL_BASLIGI, HATA_MESAJI, ZAMAN_ASIMI_MESAJI)

    try:
        oneriler = cevabi_ayristir(metin)
    except tanima_api.TanimaHatasi:
        tanima_api.terminal_yaz(f'HATA - Cevap JSON olarak okunamadı. Gelen cevap: {str(metin)[:500]}',
                                TERMINAL_BASLIGI)
        raise
    if len(oneriler) == 0:
        raise tanima_api.TanimaHatasi(BOS_CEVAP_MESAJI)
    return oneriler


def ayni_adli_tarif(ad):
    """Aynı adlı kayıtlı tarifi döndürür (büyük/küçük harf farkı önemsiz), yoksa None."""
    aranan = ad_duzenle(ad)
    for tarif in Tarif.objects.all():
        if ad_duzenle(tarif.ad) == aranan:
            return tarif
    return None


def _malzeme_yazisi(satir):
    """'🍅 Domates: 2 adet' gibi kart satırı yazar."""
    return (emoji.malzeme_emojisi(satir['ad']) + ' ' + ad_gorunumu(satir['ad']) + ': '
            + birimler.miktar_yazisi(satir['miktar'], satir['birim']))


def onerileri_hazirla(oneriler, stok_sozlugu):
    """Önerileri karta hazırlar: malzemeler GERÇEK stokla karşılaştırılıp 'stokta' ve 'eksik' diye ayrılır.

    'kayitli_tarif': aynı adlı tarif zaten varsa o tarif (kartta "Kaydet" yerine "Tarife git" çıkar).
    """
    kategori_adlari = dict(KATEGORI_SECENEKLERI)
    kartlar = []
    for sira, oneri in enumerate(oneriler):
        stokta = []
        eksik = []
        for satir in oneri['malzemeler']:
            malzeme = Malzeme.objects.filter(ad=satir['ad']).first()
            if malzeme is None:
                continue   # öneriden sonra admin'den silinmiş
            if tarif_eslestirme.yeterli_mi(malzeme, satir['miktar'], satir['birim'], stok_sozlugu):
                stokta.append(_malzeme_yazisi(satir))
            else:
                eksik.append(_malzeme_yazisi(satir))

        kartlar.append({
            'sira': sira,
            'ad': oneri['ad'],
            'emoji': emoji.kategori_emojisi(oneri['kategori']),
            'kategori_adi': kategori_adlari[oneri['kategori']],
            'sure_dakika': oneri['sure_dakika'],
            'stokta': stokta,
            'eksik': eksik,
            'yapilis': oneri['yapilis'],
            'kayitli_tarif': ayni_adli_tarif(oneri['ad']),
        })
    return kartlar


def tarife_kaydet(oneri):
    """Öneriyi normal Tarif olarak (fotoğrafsız) kaydeder. Döndürür: (tarif, yeni_mi).

    Aynı adda tarif varsa hiçbir şey kaydedilmez, var olan tarif döner: (tarif, False).
    Tarif ve malzemeleri tek transaction içinde yazılır: ya hepsi ya hiçbiri.
    """
    var_olan = ayni_adli_tarif(oneri['ad'])
    if var_olan is not None:
        return (var_olan, False)

    adimlar = []
    for numara, adim in enumerate(oneri['yapilis'], start=1):
        adimlar.append(f'{numara}. {adim}')

    aciklama = '✨ Yapay zekâ önerisi'
    if oneri['sure_dakika'] > 0:
        aciklama = aciklama + f' · yaklaşık {oneri["sure_dakika"]} dakika'

    with transaction.atomic():
        tarif = Tarif.objects.create(
            ad=oneri['ad'],
            kategori=oneri['kategori'],
            aciklama=aciklama,
            yapilis='\n'.join(adimlar),
        )
        for satir in oneri['malzemeler']:
            malzeme = Malzeme.objects.filter(ad=satir['ad']).first()
            if malzeme is None:
                continue
            TarifMalzemesi.objects.create(tarif=tarif, malzeme=malzeme,
                                          miktar=satir['miktar'], birim=satir['birim'])
    return (tarif, True)
