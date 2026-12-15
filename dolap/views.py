# Sayfa fonksiyonları: formu okur, modül fonksiyonunu çağırır, şablonu döndürür.
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import StokDuzenleForm, StokEkleForm
from .models import StokKalemi
from .models import ad_gorunumu
from .moduller import birimler, kalori, stok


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
