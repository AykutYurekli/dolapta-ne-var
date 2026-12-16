# Yemek geçmişinin pandas ile analizi. Önemli fonksiyon: istatistikleri_hesapla.
# Fikir: veritabanındaki kayıtlar önce bir tabloya (DataFrame) dönüştürülür, sonra
# groupby (aynı olanları bir araya getir), sum / size (topla / say) ve sort_values (sırala) ile özetlenir.
from datetime import timedelta

import pandas as pd
from django.utils import timezone

from ..models import YemekGecmisi
from . import birimler

GUN_SAYISI = 14    # günlük kalori grafiği kaç günü gösterir
ILK_KAC = 5        # "en çok" listelerinde kaç satır olur


def yemek_tablosu(kayitlar):
    """Her yemek bir satır olacak şekilde tablo kurar: gun, tarif, kalori."""
    satirlar = []
    for kayit in kayitlar:
        satirlar.append({
            'gun': timezone.localdate(kayit.tarih),   # saat bilgisi atılır, Türkiye saatine göre gün
            'tarif': kayit.tarif.ad,
            'kalori': kayit.toplam_kalori,
        })
    return pd.DataFrame(satirlar, columns=['gun', 'tarif', 'kalori'])


def tuketim_tablosu(kayitlar):
    """Her yemekte kullanılan her malzeme bir satır olacak şekilde tablo kurar: malzeme, gram.

    Miktarlar tarifin ŞU ANKİ malzeme listesinden alınır (geçmiş kaydı sadece tarifi tutar).
    Adet olanlar birimler.gram_cinsinden ile grama çevrilir; gramı bilinmeyen malzeme atlanır.
    """
    satirlar = []
    for kayit in kayitlar:
        for tarif_malzemesi in kayit.tarif.malzemeler.all():
            malzeme = tarif_malzemesi.malzeme
            try:
                gram = birimler.gram_cinsinden(malzeme, tarif_malzemesi.miktar, tarif_malzemesi.birim)
            except ValueError:
                continue
            satirlar.append({'malzeme': malzeme.ad, 'gram': gram})
    return pd.DataFrame(satirlar, columns=['malzeme', 'gram'])


def gunluk_kalori(yemekler, bugun):
    """Son 14 günün her günü için toplam kalori: [(gün, kcal), ...] eskiden yeniye."""
    gunler = []
    for kac_gun_once in range(GUN_SAYISI - 1, -1, -1):   # 13, 12, ..., 1, 0
        gunler.append(bugun - timedelta(days=kac_gun_once))

    # Aynı günün kalorilerini topla; sonra 14 günlük listeye oturt, yemek olmayan güne 0 yaz
    toplamlar = yemekler.groupby('gun')['kalori'].sum()
    toplamlar = toplamlar.reindex(gunler, fill_value=0)

    sonuc = []
    for gun, kcal in toplamlar.items():
        sonuc.append((gun, int(kcal)))
    return sonuc


def en_cok_yapilan(yemekler):
    """En çok yapılan 5 tarif: [(tarif adı, kaç kez), ...] çoktan aza, eşitse alfabetik."""
    sayilar = yemekler.groupby('tarif').size().reset_index(name='sayi')   # her tariften kaç satır var
    sayilar = sayilar.sort_values(['sayi', 'tarif'], ascending=[False, True]).head(ILK_KAC)

    sonuc = []
    for satir in sayilar.itertuples():
        sonuc.append((satir.tarif, int(satir.sayi)))
    return sonuc


def en_cok_tuketilen(tuketim):
    """En çok tüketilen 5 malzeme: [(malzeme adı, toplam gram), ...] çoktan aza, eşitse alfabetik."""
    toplamlar = tuketim.groupby('malzeme', as_index=False)['gram'].sum()   # aynı malzemeyi topla
    toplamlar = toplamlar.sort_values(['gram', 'malzeme'], ascending=[False, True]).head(ILK_KAC)

    sonuc = []
    for satir in toplamlar.itertuples():
        sonuc.append((satir.malzeme, round(float(satir.gram))))
    return sonuc


def gunluk_ortalama(gunluk):
    """Yemek yapılan günlerin ortalama kalorisi. Hiç yemek yapılmayan günler ortalamayı düşürmez."""
    dolu_gunler = []
    for gun, kcal in gunluk:
        if kcal > 0:
            dolu_gunler.append(kcal)
    if len(dolu_gunler) == 0:
        return 0
    return round(sum(dolu_gunler) / len(dolu_gunler))


def istatistikleri_hesapla(bugun=None):
    """İstatistik sayfasının bütün sayılarını sözlük olarak döndürür. Geçmiş boşsa None.

    Günlük kalori son 14 günü, toplam sayı ve "en çok" listeleri bütün kayıtları kapsar.
    """
    if bugun is None:
        bugun = timezone.localdate()

    kayitlar = list(YemekGecmisi.objects.select_related('tarif')
                    .prefetch_related('tarif__malzemeler__malzeme'))
    if len(kayitlar) == 0:
        return None

    yemekler = yemek_tablosu(kayitlar)
    gunluk = gunluk_kalori(yemekler, bugun)
    tarifler = en_cok_yapilan(yemekler)
    return {
        'toplam_yemek': len(yemekler),
        'gunluk_ortalama': gunluk_ortalama(gunluk),
        'en_sevilen': tarifler[0][0],
        'gunluk_kalori': gunluk,
        'en_cok_yapilan': tarifler,
        'en_cok_tuketilen': en_cok_tuketilen(tuketim_tablosu(kayitlar)),
    }
