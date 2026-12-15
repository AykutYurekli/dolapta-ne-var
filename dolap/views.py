# Sayfa fonksiyonları: formu okur, modül fonksiyonunu çağırır, şablonu döndürür.
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import StokDuzenleForm, StokEkleForm
from .models import StokKalemi
from .moduller import birimler, stok


def ana_sayfa(request):
    """Karşılama sayfasını gösterir."""
    return render(request, 'dolap/ana_sayfa.html')


def stok_sayfasi(request):
    """Stok listesini tablo olarak gösterir."""
    satirlar = []
    for kalem in stok.stok_listesi():
        satirlar.append({
            'kalem': kalem,
            'miktar': birimler.sayi_yazisi(kalem.miktar),
        })
    return render(request, 'dolap/stok_listesi.html', {'satirlar': satirlar})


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
                messages.success(request, 'Stok güncellendi.')
                return redirect('stok_sayfasi')
            except ValueError as hata:
                messages.error(request, str(hata))
    else:
        form = StokDuzenleForm(initial={'miktar': kalem.miktar, 'birim': kalem.birim})
    return render(request, 'dolap/stok_form.html', {'form': form, 'baslik': kalem.malzeme.ad + ' — düzenle'})


def stok_sil(request, pk):
    """GET: silme onayı sorar. POST: kalemi siler."""
    kalem = get_object_or_404(StokKalemi, pk=pk)
    if request.method == 'POST':
        stok.stok_sil(kalem)
        messages.success(request, f'{kalem.malzeme.ad} stoktan silindi.')
        return redirect('stok_sayfasi')
    yazi = birimler.miktar_yazisi(kalem.miktar, kalem.birim)
    return render(request, 'dolap/stok_sil.html', {'kalem': kalem, 'yazi': yazi})
