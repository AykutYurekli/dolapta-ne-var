# Sayfa fonksiyonları: formu okur, modül fonksiyonunu çağırır, şablonu döndürür.
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import StokDuzenleForm, StokEkleForm
from .models import StokKalemi, Tarif, ad_gorunumu
from .moduller import birimler, kalori, stok, tarif_eslestirme


def ana_sayfa(request):
    """Karşılama sayfasını gösterir."""
    return render(request, 'dolap/ana_sayfa.html')


def stok_sayfasi(request):
    """Stok listesini tablo olarak gösterir."""
    kalemler = stok.stok_listesi()
    satirlar = []
    for kalem in kalemler:
        satirlar.append({
            'kalem': kalem,
            'ad': ad_gorunumu(kalem.malzeme.ad),
            'miktar': birimler.sayi_yazisi(kalem.miktar),
            'kcal': kalori.tahmini_kalori(kalem.malzeme, kalem.miktar, kalem.birim),
        })
    toplam = kalori.toplam_kalori(kalemler)
    return render(request, 'dolap/stok_listesi.html', {'satirlar': satirlar, 'toplam_kcal': toplam})


def stok_ekle(request):
    """Elle malzeme ekleme formu. Başarılıysa stok sayfasına döner."""
    if request.method == 'POST':
        form = StokEkleForm(request.POST)
        if form.is_valid():
            try:
                stok.stoga_ekle(form.cleaned_data['ad'], form.cleaned_data['miktar'], form.cleaned_data['birim'])
                messages.success(request, 'Malzeme stoğa eklendi.')
                return redirect('stok_sayfasi')
            except ValueError as hata:
                messages.error(request, str(hata))
    else:
        form = StokEkleForm(initial={'birim': 'adet'})
    return render(request, 'dolap/stok_form.html', {'form': form, 'baslik': 'Stoğa malzeme ekle'})


def stok_duzenle(request, pk):
    """Bir stok kaleminin miktarını ve birimini düzenler."""
    kalem = get_object_or_404(StokKalemi, pk=pk)
    if request.method == 'POST':
        form = StokDuzenleForm(request.POST)
        if form.is_valid():
            try:
                stok.stok_guncelle(kalem, form.cleaned_data['miktar'], form.cleaned_data['birim'])
                stok.malzeme_guncelle(kalem.malzeme, form.cleaned_data['adet_gram'], form.cleaned_data['kalori_100g'])
                messages.success(request, 'Stok güncellendi.')
                return redirect('stok_sayfasi')
            except ValueError as hata:
                messages.error(request, str(hata))
    else:
        form = StokDuzenleForm(initial={
            'miktar': kalem.miktar,
            'birim': kalem.birim,
            'adet_gram': kalem.malzeme.adet_gram,
            'kalori_100g': kalem.malzeme.kalori_100g,
        })
    return render(request, 'dolap/stok_form.html', {'form': form, 'baslik': ad_gorunumu(kalem.malzeme.ad) + ' — düzenle'})


def stok_sil(request, pk):
    """GET: silme onayı sorar. POST: kalemi siler."""
    kalem = get_object_or_404(StokKalemi, pk=pk)
    if request.method == 'POST':
        stok.stok_sil(kalem)
        messages.success(request, f'{ad_gorunumu(kalem.malzeme.ad)} stoktan silindi.')
        return redirect('stok_sayfasi')
    yazi = birimler.miktar_yazisi(kalem.miktar, kalem.birim)
    return render(request, 'dolap/stok_sil.html', {'kalem': kalem, 'ad': ad_gorunumu(kalem.malzeme.ad), 'yazi': yazi})


def _eksik_yazilari(eksikler):
    """Eksik listesini ekranda gösterilecek kısa yazılara çevirir."""
    yazilar = []
    for eksik in eksikler:
        yazilar.append(
            ad_gorunumu(eksik['ad']) + ': ' + birimler.miktar_yazisi(eksik['eksik'], eksik['birim']) + ' eksik'
            + ' (stokta ' + birimler.miktar_yazisi(eksik['stokta'], eksik['birim']) + ')'
        )
    return yazilar


def tarifler_sayfasi(request):
    """Tarifleri ikiye ayırır: şimdi yapılabilenler ve biraz alışverişle yapılabilenler."""
    tarifler = Tarif.objects.prefetch_related('malzemeler__malzeme')
    sonuclar = tarif_eslestirme.tarifleri_sirala(tarifler, stok.stok_sozlugu())

    yapilabilenler = []
    alisverisle = []
    for sonuc in sonuclar:
        kart = {
            'tarif': sonuc['tarif'],
            'hata': sonuc['hata'],
            'oneri': '',
            'eksikler': _eksik_yazilari(sonuc['eksikler']),
        }
        if sonuc['hata']:
            alisverisle.append(kart)   # hesaplanamadı: alt bölümde uyarıyla gösterilir
            continue
        kart['oneri'] = tarif_eslestirme.oneri_cumlesi(sonuc['tarif'], sonuc['eksikler'])
        if len(sonuc['eksikler']) == 0:
            yapilabilenler.append(kart)
        else:
            alisverisle.append(kart)

    return render(request, 'dolap/tarifler.html', {
        'yapilabilenler': yapilabilenler,
        'alisverisle': alisverisle,
    })


def tarif_detay(request, pk):
    """Tarifin malzemelerini (stokta var/yok işaretiyle) ve yapılışını gösterir."""
    tarif = get_object_or_404(Tarif, pk=pk)
    return _tarif_detay_goster(request, tarif, [])


def yemegi_yaptim(request, pk):
    """POST: tarifin malzemelerini stoktan düşer. Eksik varsa stok değişmez, eksikler gösterilir."""
    tarif = get_object_or_404(Tarif, pk=pk)
    if request.method != 'POST':
        return redirect('tarif_detay', pk=pk)

    try:
        basarili, eksikler = stok.tariften_dus(tarif)
    except ValueError as hata:
        messages.error(request, 'Yemek kaydedilemedi, stok değişmedi. ' + str(hata))
        return redirect('tarif_detay', pk=pk)

    if basarili:
        messages.success(request, 'Afiyet olsun! Stok güncellendi.')
        return redirect('stok_sayfasi')

    messages.error(request, 'Yemek kaydedilemedi, stok değişmedi. Eksik malzemeler:')
    return _tarif_detay_goster(request, tarif, _eksik_yazilari(eksikler))


def _tarif_detay_goster(request, tarif, dusme_eksikleri):
    """Tarif detay sayfasını hazırlar. dusme_eksikleri: 'Yemeği yaptım' başarısızsa kırmızı liste."""
    hata = ''
    try:
        eksikler = tarif_eslestirme.eksikleri_bul(tarif, stok.stok_sozlugu())
    except ValueError as hata_nesnesi:
        eksikler = []
        hata = str(hata_nesnesi)

    eksik_adlari = {}
    for eksik in eksikler:
        eksik_adlari[eksik['ad']] = eksik

    satirlar = []
    for tarif_malzemesi in tarif.malzemeler.select_related('malzeme'):
        ad = tarif_malzemesi.malzeme.ad
        satir = {
            'ad': ad_gorunumu(ad),
            'miktar': birimler.miktar_yazisi(tarif_malzemesi.miktar, tarif_malzemesi.birim),
            'var': ad not in eksik_adlari,
            'eksik': '',
        }
        if ad in eksik_adlari:
            eksik = eksik_adlari[ad]
            satir['eksik'] = birimler.miktar_yazisi(eksik['eksik'], eksik['birim'])
        satirlar.append(satir)

    return render(request, 'dolap/tarif_detay.html', {
        'tarif': tarif,
        'satirlar': satirlar,
        'hata': hata,
        'oneri': tarif_eslestirme.oneri_cumlesi(tarif, eksikler),
        'yapilabilir': len(eksikler) == 0,
        'dusme_eksikleri': dusme_eksikleri,
    })
