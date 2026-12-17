# Tarif - stok karşılaştırması: hangi tarif yapılabilir, hangisi için ne eksik?
# Önemli fonksiyonlar: eksikleri_bul, tarifleri_sirala, oneri_cumlesi, yeterli_mi.
# Kişi sayısı verilirse miktarlar porsiyon.py ile ölçeklenir; verilmezse tarifin kendi porsiyonu.
# Karşılaştırma gram üzerinden yapılır (birimler.gram_cinsinden), eksik tarifteki birimle gösterilir.
# Bir malzemenin 1 adet gramı bilinmiyorsa eksikleri_bul ValueError fırlatır; tarifleri_sirala bunu yakalar.
import math

from . import birimler, porsiyon

# Ondalıklı sayılarda küçük yuvarlama hatalarını yok saymak için pay
PAY = 0.0001


def _stoktaki_gram(malzeme, stok_sozlugu):
    """Malzemenin stoktaki miktarını gram olarak döndürür. Stokta yoksa 0."""
    kalem = stok_sozlugu.get(malzeme.ad)
    if kalem is None:
        return 0
    return birimler.gram_cinsinden(malzeme, kalem.miktar, kalem.birim)


def _gramdan_tarif_birimine(malzeme, gram, birim):
    """Gram miktarını tarifteki birime çevirir (adet ise adede)."""
    return birimler.birime_cevir(malzeme, gram, 'gram', birim)


def yeterli_mi(malzeme, miktar, birim, stok_sozlugu):
    """Stoktaki miktar bu ihtiyaca yetiyor mu? (Gram üzerinden karşılaştırılır.)"""
    gereken_gram = birimler.gram_cinsinden(malzeme, miktar, birim)
    return _stoktaki_gram(malzeme, stok_sozlugu) + PAY >= gereken_gram


def eksikleri_bul(tarif, stok_sozlugu, kisi=None):
    """Tarifin stokta yetmeyen malzemelerini liste olarak döndürür. Liste boşsa tarif yapılabilir.

    stok_sozlugu: {malzeme adı: StokKalemi}
    kisi: kaç kişi için bakılacak (verilmezse tarifin kendi porsiyonu).
    Her eksik bir sözlüktür: ad, gereken, stokta, eksik, birim (hepsi tarifteki birimle).
    Adetli bir malzemenin gramı bilinmiyorsa ValueError fırlatır.
    """
    eksikler = []
    for satir in porsiyon.olcekli_malzemeler(tarif, kisi):
        malzeme = satir['malzeme']
        gereken_gram = birimler.gram_cinsinden(malzeme, satir['miktar'], satir['birim'])
        stoktaki_gram = _stoktaki_gram(malzeme, stok_sozlugu)

        if stoktaki_gram + PAY >= gereken_gram:
            continue   # yeterli

        birim = satir['birim']
        eksik = _gramdan_tarif_birimine(malzeme, gereken_gram - stoktaki_gram, birim)
        if birim == 'adet':
            eksik = math.ceil(eksik - PAY)   # 1.2 adet eksikse 2 adet alınmalı

        eksikler.append({
            'ad': malzeme.ad,
            'gereken': satir['miktar'],
            'stokta': _gramdan_tarif_birimine(malzeme, stoktaki_gram, birim),
            'eksik': eksik,
            'birim': birim,
        })
    return eksikler


def _siralama_anahtari(sonuc):
    """Sıralama ölçütü: hatalı tarifler en sona; sonra eksik sayısı az olan; eşitse tarif adı."""
    if sonuc['hata']:
        hatali_mi = 1
    else:
        hatali_mi = 0
    return (hatali_mi, len(sonuc['eksikler']), sonuc['tarif'].ad)


def tarifleri_sirala(tarifler, stok_sozlugu):
    """Tarifleri önce yapılabilenler, sonra eksiği az olanlar gelecek şekilde sıralar.

    Her eleman: {'tarif': Tarif, 'eksikler': [...], 'hata': ''}
    Gramajı bilinmeyen malzeme yüzünden hesaplanamayan tarifte 'hata' doludur; diğerleri etkilenmez.
    """
    sonuclar = []
    for tarif in tarifler:
        try:
            eksikler = eksikleri_bul(tarif, stok_sozlugu)
            hata = ''
        except ValueError as hata_nesnesi:
            eksikler = []
            hata = str(hata_nesnesi)
        sonuclar.append({'tarif': tarif, 'eksikler': eksikler, 'hata': hata})
    sonuclar.sort(key=_siralama_anahtari)
    return sonuclar


def oneri_cumlesi(tarif, eksikler):
    """'2 adet yumurta ve 50 g peynir alırsan Omlet yapabilirsin.' gibi tek cümle kurar."""
    if len(eksikler) == 0:
        return f'{tarif.ad} için her şey stokta, hemen yapabilirsin.'

    parcalar = []
    for eksik in eksikler:
        parcalar.append(birimler.miktar_yazisi(eksik['eksik'], eksik['birim']) + ' ' + eksik['ad'])

    if len(parcalar) == 1:
        alinacaklar = parcalar[0]
    else:
        alinacaklar = ', '.join(parcalar[:-1]) + ' ve ' + parcalar[-1]
    return f'{alinacaklar} alırsan {tarif.ad} yapabilirsin.'
