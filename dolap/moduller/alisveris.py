# Akıllı alışveriş: stokta olmayan (ya da yetmeyen) malzemelerden EN FAZLA 3 tane seçer,
# öyle ki alınınca en çok yeni tarif yapılabilir hale gelsin. Önemli fonksiyonlar:
# alisveris_onerisi (algoritmanın kendisi, saf hesap) ve ana_sayfa_alisverisi (veritabanından okuyup ekrana hazırlar).
#
# ALGORİTMA (açgözlü / greedy):
#   1. Her tarif için eksikleri_bul ile eksik malzemeleri ve ne kadar eksik olduklarını bul.
#   2. 3 adım boyunca: tüm aday malzemeleri tek tek dene. "Şu ana kadar seçilenler + bu aday" alınırsa
#      kaç YENİ tarif tamamlanıyor, ona bak; en çok tamamlayanı seç. Hiçbiri tarif tamamlamıyorsa
#      en çok tarifin eksiğini azaltanı seç (bir sonraki adımda tarif açmaya yaklaştırır).
#      Eşitlikte alfabetik sırada önce geleni seç (sonuç her çalıştırmada aynı olsun).
#   3. Sonunda hiçbir açılan tarife yaramayan seçimleri at; her malzemenin alınacak miktarını hesapla.
#
# KARMAŞIKLIK: k = seçilecek malzeme (3), m = aday malzeme, t = eksikli tarif, e = bir tarifteki eksik sayısı.
#   Açgözlü yöntem: k * m * t * e işlem. Demo verisinde 3 * ~60 * ~30 * ~5 ≈ 27.000 küçük işlem, anında biter.
#   Bütün üçlüleri denemek (kaba kuvvet): m^3 / 6 üçlü * t * e ≈ 36.000 * 150 ≈ 5 milyon işlem.
# NEDEN AÇGÖZLÜ YETERLİ: Bu problem "en iyi k malzemeyi seç" türünde; malzeme sayısı büyüdükçe en iyi cevabı
#   garanti eden yöntemler çok yavaşlar. Açgözlü yöntem her zaman en iyiyi bulmaz (örnek: A tek başına
#   1 tarif açarken B ile C birlikte 2 tarif açıyorsa ve sadece 2 malzeme alınabiliyorsa, A'yı seçer ve 1'de
#   kalır). Ama k = 3 gibi küçük bir sayıda ve "eksiği azaltanı seç" kuralıyla sonuç neredeyse hep
#   en iyiye eşit ya da çok yakın; üstelik her adımı "bu malzeme şu tarifleri açtı" diye açıklanabilir.
from ..models import Tarif, ad_gorunumu
from . import birimler, emoji, gorsel, stok, tarif_eslestirme

EN_FAZLA_MALZEME = 3   # en fazla kaç malzeme önerilecek


def _eksikli_tarifler(tarifler, stok_sozlugu):
    """Eksiği olan her tarif için {'tarif', 'eksikler': {ad: eksik sözlüğü}} listesi döndürür.

    Zaten yapılabilen tarifler ve gramajı bilinmediği için hesaplanamayan tarifler listeye girmez.
    """
    sonuc = []
    for tarif in tarifler:
        try:
            eksik_listesi = tarif_eslestirme.eksikleri_bul(tarif, stok_sozlugu)
        except ValueError:
            continue   # hesaplanamayan tarifi atla, diğerleri etkilenmesin
        if len(eksik_listesi) == 0:
            continue   # bu tarif zaten yapılabiliyor, "yeni" sayılmaz

        # Eksikleri ada göre sözlüğe koy: "bu malzeme bu tarifte eksik mi?" sorusu kolaylaşır
        eksikler = {}
        for eksik in eksik_listesi:
            eksikler[eksik['ad']] = eksik
        sonuc.append({'tarif': tarif, 'eksikler': eksikler})
    return sonuc


def _tamamlaniyor_mu(eksikler, secilenler):
    """Tarifin bütün eksikleri seçilen malzemelerin içindeyse True döner."""
    for ad in eksikler:
        if ad not in secilenler:
            return False
    return True


def _puan(aday, secilenler, eksikli_tarifler):
    """Adayı seçilenlere ekleyince (açılan yeni tarif sayısı, eksiği azalan tarif sayısı) döndürür.

    Python demetleri soldan karşılaştırır: önce açılan tarif sayısına, eşitse eksiği azalan tarif sayısına bakılır.
    """
    denenen = secilenler + [aday]
    acilan = 0
    azalan = 0
    for durum in eksikli_tarifler:
        eksikler = durum['eksikler']
        if _tamamlaniyor_mu(eksikler, secilenler):
            continue   # bu tarif önceki seçimlerle zaten açıldı, yeni sayılmaz
        if _tamamlaniyor_mu(eksikler, denenen):
            acilan = acilan + 1   # bu aday tarifin son eksiğini kapattı
        elif aday in eksikler:
            azalan = azalan + 1   # tarif açılmadı ama eksiği bir azaldı
    return (acilan, azalan)


def _adaylar(eksikli_tarifler):
    """Herhangi bir tarifte eksik olan bütün malzeme adlarını alfabetik sırayla döndürür."""
    adlar = set()
    for durum in eksikli_tarifler:
        for ad in durum['eksikler']:
            adlar.add(ad)
    return sorted(adlar)


def _acilan_tarifler(eksikli_tarifler, secilenler):
    """Seçilen malzemeler alınınca tamamlanan tariflerin durum listesini döndürür."""
    acilanlar = []
    for durum in eksikli_tarifler:
        if _tamamlaniyor_mu(durum['eksikler'], secilenler):
            acilanlar.append(durum)
    return acilanlar


def _alinacak_miktar(ad, acilanlar):
    """Malzemeden ne kadar alınmalı: açılan tariflerdeki en büyük eksik (gram üzerinden karşılaştırılır).

    Tarifler tek tek yapılacağı için eksikler toplanmaz; en çok isteyen tarife yeten miktar hepsine yeter.
    Sonuç (malzeme, miktar, birim) olarak, o tarifteki birimle döner.
    """
    en_buyuk = None   # (gram, malzeme, miktar, birim)
    for durum in acilanlar:
        if ad not in durum['eksikler']:
            continue
        eksik = durum['eksikler'][ad]
        malzeme = _malzemeyi_bul(durum['tarif'], ad)
        gram = birimler.gram_cinsinden(malzeme, eksik['eksik'], eksik['birim'])
        if en_buyuk is None or gram > en_buyuk[0]:
            en_buyuk = (gram, malzeme, eksik['eksik'], eksik['birim'])
    return en_buyuk[1], en_buyuk[2], en_buyuk[3]


def _malzemeyi_bul(tarif, ad):
    """Tarifin malzemeleri arasından adı verilen Malzeme nesnesini döndürür."""
    for tarif_malzemesi in tarif.malzemeler.all():
        if tarif_malzemesi.malzeme.ad == ad:
            return tarif_malzemesi.malzeme
    return None


def alisveris_onerisi(tarifler, stok_sozlugu, en_fazla=EN_FAZLA_MALZEME):
    """Açgözlü yöntemle en fazla 'en_fazla' malzeme seçer ve sonucu sözlük olarak döndürür.

    'durum' üç değerden biridir:
      'gerek_yok'  -> eksiği olan tarif yok (her şey yapılabiliyor ya da tarif yok)
      'acilmiyor'  -> 3 malzeme alınsa bile hiçbir tarif tamamlanmıyor
      'oneri'      -> 'alinacaklar' [{'malzeme', 'miktar', 'birim'}] ve 'acilan_tarifler' [Tarif] dolu
    """
    sonuc = {'durum': 'gerek_yok', 'alinacaklar': [], 'acilan_tarifler': []}

    # Adım 1: her tarifin eksiklerini bul
    eksikli_tarifler = _eksikli_tarifler(tarifler, stok_sozlugu)
    if len(eksikli_tarifler) == 0:
        return sonuc

    # Adım 2: açgözlü seçim. Her turda bütün adayları dene, en yüksek puanlıyı al.
    adaylar = _adaylar(eksikli_tarifler)
    secilenler = []
    for tur in range(en_fazla):
        en_iyi_aday = None
        en_iyi_puan = (0, 0)
        for aday in adaylar:   # alfabetik sırayla; sadece DAHA BÜYÜK puan seçimi değiştirir -> eşitlikte ilk gelen kalır
            if aday in secilenler:
                continue
            puan = _puan(aday, secilenler, eksikli_tarifler)
            if puan > en_iyi_puan:
                en_iyi_aday = aday
                en_iyi_puan = puan
        if en_iyi_aday is None:
            break   # hiçbir aday işe yaramıyor (bütün tarifler açıldı)
        secilenler.append(en_iyi_aday)

    # Adım 3: açılan tarifleri bul; hiç yoksa öneri vermeye gerek yok
    acilanlar = _acilan_tarifler(eksikli_tarifler, secilenler)
    if len(acilanlar) == 0:
        sonuc['durum'] = 'acilmiyor'
        return sonuc

    # Adım 4: sadece açılan bir tarifte gerçekten eksik olan seçimleri tut, miktarını hesapla
    for ad in secilenler:
        kullaniliyor = False
        for durum in acilanlar:
            if ad in durum['eksikler']:
                kullaniliyor = True
        if not kullaniliyor:
            continue   # bu malzeme eksik azalttı ama sonunda hiçbir tarifi tamamlamadı
        malzeme, miktar, birim = _alinacak_miktar(ad, acilanlar)
        sonuc['alinacaklar'].append({'malzeme': malzeme, 'miktar': miktar, 'birim': birim})

    for durum in acilanlar:
        sonuc['acilan_tarifler'].append(durum['tarif'])
    sonuc['durum'] = 'oneri'
    return sonuc


def ana_sayfa_alisverisi():
    """Ana sayfa için öneriyi hesaplar; her malzemeye görsel, görünen ad ve okunaklı miktar ekler."""
    tarifler = Tarif.objects.order_by('ad').prefetch_related('malzemeler__malzeme')
    sonuc = alisveris_onerisi(tarifler, stok.stok_sozlugu())

    for alinacak in sonuc['alinacaklar']:
        ad = alinacak['malzeme'].ad
        alinacak['gorsel'] = gorsel.malzeme_gorseli(ad)
        alinacak['gorunen_ad'] = ad_gorunumu(ad)
        alinacak['miktar_yazisi'] = birimler.miktar_yazisi(alinacak['miktar'], alinacak['birim'])

    tarif_kartlari = []
    for tarif in sonuc['acilan_tarifler']:
        tarif_kartlari.append({'tarif': tarif, 'emoji': emoji.tarif_emojisi(tarif.ad, tarif.kategori)})
    sonuc['tarif_kartlari'] = tarif_kartlari
    return sonuc
