# Ana sayfa özeti: stoktaki malzeme sayısı, toplam tahmini kalori, şu an yapılabilen tarif sayısı,
# eksiği 1-2 malzeme olan tarif sayısı, alışveriş listesindeki ürün sayısı ve yapılabilen ilk 3 tarif.
# Önemli fonksiyon: ana_sayfa_ozeti. Hesabı kendisi yapmaz; stok, kalori ve tarif_eslestirme modüllerini çağırır.
from ..models import Tarif
from . import alisveris_listesi, emoji, kalori, stok, tarif_eslestirme

AZ_EKSIK_SINIRI = 2         # "biraz alışverişle" sayılan en fazla eksik malzeme sayısı
GOSTERILECEK_TARIF = 3      # ana sayfada gösterilecek yapılabilen tarif sayısı


def ana_sayfa_ozeti():
    """Ana sayfadaki 5 özet kartının sayılarını ve ilk 3 yapılabilen tarifi sözlük olarak döndürür."""
    kalemler = list(stok.stok_listesi())
    tarifler = Tarif.objects.prefetch_related('malzemeler__malzeme')
    sonuclar = tarif_eslestirme.tarifleri_sirala(tarifler, stok.stok_sozlugu())

    yapilabilenler = []
    az_eksikli_sayisi = 0
    for sonuc in sonuclar:
        if sonuc['hata']:
            continue   # gramajı bilinmeyen tarif hiçbir sayıya girmez
        eksik_sayisi = len(sonuc['eksikler'])
        if eksik_sayisi == 0:
            yapilabilenler.append(sonuc['tarif'])
        elif eksik_sayisi <= AZ_EKSIK_SINIRI:
            az_eksikli_sayisi = az_eksikli_sayisi + 1

    # Ekranda gösterilecek ilk 3 tarif, emojisiyle birlikte
    ilk_tarifler = []
    for tarif in yapilabilenler[:GOSTERILECEK_TARIF]:
        ilk_tarifler.append({'tarif': tarif, 'emoji': emoji.tarif_emojisi(tarif.ad, tarif.kategori)})

    return {
        'malzeme_sayisi': len(kalemler),
        'toplam_kcal': kalori.toplam_kalori(kalemler),
        'yapilabilen_sayisi': len(yapilabilenler),
        'az_eksikli_sayisi': az_eksikli_sayisi,
        'listedeki_sayisi': alisveris_listesi.kalem_sayisi(),   # alışveriş listesindeki ürün sayısı
        'ilk_tarifler': ilk_tarifler,
    }
