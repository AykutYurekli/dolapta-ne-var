# Sayfa fonksiyonları: formu okur, modül fonksiyonunu çağırır, şablonu döndürür.
import base64

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import FotografForm, OnayFormSeti, StokDuzenleForm, StokEkleForm, TarifAramaForm
from .models import StokKalemi, Tarif, ad_gorunumu
from .moduller import (alisveris, birimler, emoji, goruntu_isleme, grafikler, istatistik, kalori,
                       malzeme_listesi, ozet, qr, stok, tanima_api, tarif_arama, tarif_eslestirme,
                       tarif_onerisi)


def ana_sayfa(request):
    """Karşılama sayfası: özet kartları, akıllı alışveriş önerisi ve şu an yapılabilen ilk 3 tarif."""
    return render(request, 'dolap/ana_sayfa.html', {
        'ozet': ozet.ana_sayfa_ozeti(),
        'alisveris': alisveris.ana_sayfa_alisverisi(),
        'telefon': qr.telefon_karti(),
    })


def istatistik_sayfasi(request):
    """Yemek geçmişinin özet sayıları ve 3 grafiği. Geçmiş boşsa sadece mesaj gösterilir."""
    sonuc = istatistik.istatistikleri_hesapla()
    resimler = None
    if sonuc is not None:
        resimler = {
            'kalori': grafikler.kalori_grafigi(sonuc['gunluk_kalori']),
            'tarif': grafikler.tarif_grafigi(sonuc['en_cok_yapilan']),
            'malzeme': grafikler.malzeme_grafigi(sonuc['en_cok_tuketilen']),
        }
    return render(request, 'dolap/istatistik.html', {'istatistik': sonuc, 'grafikler': resimler})


def stok_sayfasi(request):
    """Stok listesini tablo olarak gösterir."""
    kalemler = stok.stok_listesi()
    satirlar = []
    for kalem in kalemler:
        satirlar.append({
            'kalem': kalem,
            'ad': ad_gorunumu(kalem.malzeme.ad),
            'emoji': emoji.malzeme_emojisi(kalem.malzeme.ad),
            'miktar': birimler.miktar_yazisi(kalem.miktar, kalem.birim),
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
    return _stok_formu_goster(request, form, 'Stoğa malzeme ekle')


def _stok_formu_goster(request, form, baslik):
    """Ekleme/düzenleme formunu malzeme önerileriyle birlikte gösterir."""
    return render(request, 'dolap/stok_form.html', {
        'form': form, 'baslik': baslik, 'oneriler': malzeme_listesi.oneriler(),
    })


def stok_duzenle(request, pk):
    """Stok kaleminin malzemesini/miktarını/birimini ve malzemenin adet gramını/kalorisini düzenler."""
    kalem = get_object_or_404(StokKalemi, pk=pk)
    if request.method == 'POST':
        form = StokDuzenleForm(request.POST)
        if form.is_valid():
            try:
                yeni_malzeme = form.cleaned_data['ad']
                if yeni_malzeme != kalem.malzeme:
                    # Formdaki gram/kalori eski malzemeye aitti; yeni malzemeye yazılmaz
                    stok.stok_malzemesini_degistir(kalem, yeni_malzeme)
                else:
                    stok.malzeme_guncelle(kalem.malzeme, form.cleaned_data['adet_gram'],
                                          form.cleaned_data['kalori_100g'])
                stok.stok_guncelle(kalem, form.cleaned_data['miktar'], form.cleaned_data['birim'])
                messages.success(request, 'Stok güncellendi.')
                return redirect('stok_sayfasi')
            except ValueError as hata:
                messages.error(request, str(hata))
    else:
        form = StokDuzenleForm(initial={
            'ad': ad_gorunumu(kalem.malzeme.ad),
            'miktar': kalem.miktar,
            'birim': kalem.birim,
            'adet_gram': kalem.malzeme.adet_gram,
            'kalori_100g': kalem.malzeme.kalori_100g,
        })
    return _stok_formu_goster(request, form, ad_gorunumu(kalem.malzeme.ad) + ' — düzenle')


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
            emoji.malzeme_emojisi(eksik['ad']) + ' ' + ad_gorunumu(eksik['ad']) + ': ' + birimler.miktar_yazisi(eksik['eksik'], eksik['birim']) + ' eksik'
            + ' (stokta ' + birimler.miktar_yazisi(eksik['stokta'], eksik['birim']) + ')'
        )
    return yazilar


def tarifler_sayfasi(request):
    """Tarifleri ikiye ayırır: şimdi yapılabilenler ve biraz alışverişle yapılabilenler.

    Adresteki ?ara=...&kategori=... ile arama ve kategori filtresi uygulanır.
    """
    form = TarifAramaForm(request.GET)
    arama = ''
    kategori = ''
    if form.is_valid():
        arama = form.cleaned_data['ara']
        kategori = form.cleaned_data['kategori']

    tarifler = Tarif.objects.prefetch_related('malzemeler__malzeme')
    tarifler = tarif_arama.tarifleri_filtrele(tarifler, arama, kategori)
    sonuclar = tarif_eslestirme.tarifleri_sirala(tarifler, stok.stok_sozlugu())

    yapilabilenler = []
    alisverisle = []
    for sonuc in sonuclar:
        kart = {
            'tarif': sonuc['tarif'],
            'emoji': emoji.tarif_emojisi(sonuc['tarif'].ad, sonuc['tarif'].kategori),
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
        'form': form,
        'filtre_var': arama != '' or kategori != '',
        'bulunan_sayisi': len(sonuclar),
        'yapilabilenler': yapilabilenler,
        'alisverisle': alisverisle,
    })


def tarif_onerileri(request):
    """POST: stoğu Gemini'ye gönderip 3 tarif önerisi ister. GET: son önerileri kart olarak gösterir.

    Öneriler oturumda (session) saklanır; sayfa yenilenince API tekrar çağrılmaz.
    """
    if request.method == 'POST':
        kalemler = list(stok.stok_listesi())
        if len(kalemler) == 0:
            messages.warning(request, 'Dolabın boş. Önce birkaç malzeme ekle, sonra yapay zekâya sor.')
            return redirect('tarifler_sayfasi')
        try:
            oneriler = tarif_onerisi.tarif_oner(kalemler)
        except tanima_api.TanimaHatasi as hata:
            messages.error(request, str(hata))
            return redirect('tarifler_sayfasi')
        request.session[tarif_onerisi.OTURUM_ANAHTARI] = oneriler
        return redirect('tarif_onerileri')

    oneriler = request.session.get(tarif_onerisi.OTURUM_ANAHTARI)
    if not oneriler:
        return redirect('tarifler_sayfasi')
    return render(request, 'dolap/tarif_onerileri.html', {
        'kartlar': tarif_onerisi.onerileri_hazirla(oneriler, stok.stok_sozlugu()),
    })


def tarif_onerisini_kaydet(request, sira):
    """POST: oturumdaki 'sira' numaralı öneriyi normal tarif olarak kaydeder (aynı ad varsa kaydetmez)."""
    if request.method != 'POST':
        return redirect('tarif_onerileri')

    oneriler = request.session.get(tarif_onerisi.OTURUM_ANAHTARI) or []
    if sira >= len(oneriler):
        messages.error(request, 'Bu öneri artık yok. Yapay zekâya yeniden sorabilirsin.')
        return redirect('tarifler_sayfasi')

    tarif, yeni_mi = tarif_onerisi.tarife_kaydet(oneriler[sira])
    if yeni_mi:
        messages.success(request, f'{tarif.ad} tariflerine kaydedildi.')
    else:
        messages.warning(request, f'{tarif.ad} adında bir tarif zaten var, tekrar kaydedilmedi.')
    return redirect('tarif_onerileri')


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
            'emoji': emoji.malzeme_emojisi(ad),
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
        'tarif_emoji': emoji.tarif_emojisi(tarif.ad, tarif.kategori),
        'satirlar': satirlar,
        'hata': hata,
        'oneri': tarif_eslestirme.oneri_cumlesi(tarif, eksikler),
        'yapilabilir': len(eksikler) == 0,
        'dusme_eksikleri': dusme_eksikleri,
    })


def fotograftan_ekle(request):
    """GET: yükleme formu. POST: fotoğrafı hazırla, Gemini ile tanı, düzenlenebilir tabloyu göster.

    Bu adımda stoğa HİÇBİR ŞEY kaydedilmez.
    """
    if request.method != 'POST':
        return _fotograf_formu_goster(request, FotografForm())

    form = FotografForm(request.POST, request.FILES)
    if not form.is_valid():
        return _fotograf_formu_goster(request, form)

    try:
        jpeg = goruntu_isleme.fotografi_hazirla(request.FILES['fotograf'].read())
        tanimlananlar = tanima_api.malzemeleri_tani(jpeg, stok.malzeme_adlari())
    except (ValueError, tanima_api.TanimaHatasi) as hata:
        messages.error(request, str(hata))
        return _fotograf_formu_goster(request, form)

    if len(tanimlananlar) == 0:
        messages.warning(request, 'Fotoğrafta malzeme bulunamadı. Boş satırlara kendin yazabilirsin.')

    # Miktarları okunaklı yaz: 3.0 yerine 3, 150.5 olduğu gibi
    baslangic_satirlari = []
    for malzeme in tanimlananlar:
        baslangic_satirlari.append({
            'ad': malzeme['ad'],
            'miktar': birimler.sayi_yazisi(malzeme['miktar']),
            'birim': malzeme['birim'],
        })

    return render(request, 'dolap/fotograf_onay.html', {
        'formset': OnayFormSeti(initial=baslangic_satirlari),
        'oneriler': malzeme_listesi.oneriler(),
        'onizleme': base64.b64encode(jpeg).decode('ascii'),
    })


def _fotograf_formu_goster(request, form):
    """Yükleme sayfasını gösterir (anahtar yoksa önceden uyarı verir)."""
    return render(request, 'dolap/fotograf_yukle.html', {
        'form': form,
        'anahtar_var': tanima_api.anahtar_var_mi(),
    })


def _onay_tablosu_goster(request, formset):
    """Onay tablosunu hatalarıyla birlikte yeniden gösterir."""
    return render(request, 'dolap/fotograf_onay.html', {
        'formset': formset, 'oneriler': malzeme_listesi.oneriler(),
    })


def fotograf_onayla(request):
    """POST: kullanıcının düzelttiği tabloyu okur, "Ekle" işaretli satırları stoğa ekler."""
    if request.method != 'POST':
        return redirect('fotograftan_ekle')

    formset = OnayFormSeti(request.POST)
    if not formset.is_valid():
        messages.error(request, 'Tabloda hatalı satırlar var, lütfen düzelt.')
        return _onay_tablosu_goster(request, formset)

    eklenecekler = []
    for form in formset:
        veri = form.cleaned_data
        if not veri.get('ad') or not veri.get('ekle'):
            continue   # boş satır veya "Ekle" işareti kaldırılmış
        eklenecekler.append({'ad': veri['ad'], 'miktar': veri['miktar'], 'birim': veri['birim']})

    if len(eklenecekler) == 0:
        messages.warning(request, 'Eklenecek malzeme yok.')
        return _onay_tablosu_goster(request, formset)

    try:
        sayi = stok.coklu_stoga_ekle(eklenecekler)
    except ValueError as hata:
        messages.error(request, 'Hiçbir malzeme eklenmedi. ' + str(hata))
        return _onay_tablosu_goster(request, formset)

    messages.success(request, f'{sayi} malzeme stoğa eklendi.')
    return redirect('stok_sayfasi')
