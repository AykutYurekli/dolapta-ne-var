# İstatistik sayfasının matplotlib grafikleri. Önemli fonksiyonlar: kalori_grafigi (çizgi),
# tarif_grafigi (yatay çubuk), malzeme_grafigi (dikey çubuk). Her biri PNG'yi bellekte üretir ve
# sayfaya doğrudan gömülebilen "data:image/png;base64,..." metni döndürür; diske dosya yazılmaz.
import base64
from io import BytesIO

import matplotlib
matplotlib.use('Agg')   # ekransız çizim: sunucuda hiçbir pencere açılmaz
from matplotlib.figure import Figure  # pyplot kullanılmaz: her istek kendi şeklini çizer
from matplotlib.ticker import MaxNLocator

from ..models import ad_gorunumu

# style.css içindeki :root renkleriyle aynı
DOMATES = '#c8412a'
ZEYTIN = '#5b7a29'
HARDAL = '#e3a23b'
YAZI = '#2f2a24'

BOYUT = (5.8, 4.0)    # inç; küçük tutulur ki telefona sığınca yazılar okunabilsin
COZUNURLUK = 130


def _yeni_grafik(baslik):
    """Başlığı konmuş boş bir şekil ve çizim alanı döndürür."""
    sekil = Figure(figsize=BOYUT, dpi=COZUNURLUK, layout='constrained')
    alan = sekil.subplots()
    alan.set_title(baslik, fontsize=17, fontweight='bold', color=YAZI)
    alan.tick_params(labelsize=14, colors=YAZI)
    alan.spines['top'].set_visible(False)
    alan.spines['right'].set_visible(False)
    return sekil, alan


def _gomulu_png(sekil):
    """Şekli bellekte PNG'ye çevirip sayfaya gömülecek metin olarak döndürür."""
    bellek = BytesIO()
    sekil.savefig(bellek, format='png')
    metin = base64.b64encode(bellek.getvalue()).decode('ascii')
    return 'data:image/png;base64,' + metin


def kalori_grafigi(gunluk):
    """Çizgi grafik: gunluk = [(gün, kcal), ...]."""
    etiketler = []
    degerler = []
    for gun, kcal in gunluk:
        etiketler.append(gun.strftime('%d.%m'))
        degerler.append(kcal)

    sekil, alan = _yeni_grafik('Son 14 günün kalorisi')
    alan.plot(etiketler, degerler, color=DOMATES, linewidth=3, marker='o', markersize=7)
    alan.fill_between(etiketler, degerler, color=DOMATES, alpha=0.12)
    alan.set_ylabel('kcal', fontsize=14)
    alan.set_ylim(bottom=0)
    alan.tick_params(axis='x', labelrotation=60, labelsize=12)
    alan.grid(axis='y', alpha=0.3)
    return _gomulu_png(sekil)


def tarif_grafigi(tarifler):
    """Yatay çubuk grafik: tarifler = [(ad, kaç kez), ...]. En çok yapılan en üstte."""
    adlar = []
    sayilar = []
    for ad, sayi in tarifler:
        adlar.append(ad)
        sayilar.append(sayi)

    sekil, alan = _yeni_grafik('En çok yapılan tarifler')
    cubuklar = alan.barh(adlar, sayilar, color=ZEYTIN)
    alan.bar_label(cubuklar, padding=4, fontsize=14)   # çubuğun ucuna sayıyı yaz
    alan.invert_yaxis()                                # listenin ilk elemanı üstte olsun
    alan.set_xlabel('kaç kez yapıldı', fontsize=14)
    alan.xaxis.set_major_locator(MaxNLocator(integer=True))
    alan.margins(x=0.1)
    return _gomulu_png(sekil)


def malzeme_grafigi(malzemeler):
    """Dikey çubuk grafik: malzemeler = [(ad, gram), ...]."""
    adlar = []
    gramlar = []
    for ad, gram in malzemeler:
        adlar.append(ad_gorunumu(ad).replace(' ', '\n'))   # uzun adlar iki satıra bölünür
        gramlar.append(gram)

    sekil, alan = _yeni_grafik('En çok tüketilen malzemeler')
    cubuklar = alan.bar(adlar, gramlar, color=HARDAL)
    alan.bar_label(cubuklar, fmt='%d g', padding=3, fontsize=14)
    alan.set_ylabel('gram', fontsize=14)
    alan.margins(y=0.12)
    return _gomulu_png(sekil)
