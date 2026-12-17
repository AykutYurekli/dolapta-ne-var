# Vikipedi'den tarif fotoğrafı bulma: önce tr.wikipedia.org, bulunamazsa en.wikipedia.org (İngilizce adla).
# Önemli fonksiyonlar: tarif_fotografini_bul (sayfa + fotoğraf + lisans), dosya_adi_yap, kaynak_tablosu.
# Sayfa, adı birebir eşleşen başlıkla bulunur (serbest arama "Fırın Patates" için "Mikrodalga fırın" bulabiliyor).
# API anahtarı gerekmez. Her istekte açıklayıcı bir User-Agent gönderilir ve istekten önce beklenir (iletişim bilgisi yoksa 7 sn, varsa 1 sn).
# İnternet yoksa BaglantiHatasi fırlatılır. Site bundan etkilenmez; indirilen fotoğraflar projede kalır.
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from ..models import ad_duzenle
from . import goruntu_isleme

# Wikimedia, kim olduğunu söyleyen bir User-Agent ister; varsayılan "Python-urllib" engellenebilir.
# İletişim bilgisi (e-posta veya GitHub adresi) .env içindeki WIKI_ILETISIM ile eklenebilir; Wikimedia bunu önerir.
KULLANICI_AJANI = 'DolaptaNeVar/1.0 (MBU okul projesi, egitim amacli; tarif fotografi indirme)'
BEKLEME_SANIYE = 1      # her istekten önce bekleme (WIKI_ILETISIM varsa)
# İletişim bilgisi yoksa Wikimedia dakikada yaklaşık 10 isteğe izin verir: istekler arası 7 sn beklenir.
ILETISIMSIZ_BEKLEME_SANIYE = 7
ZAMAN_ASIMI = 20        # saniye
FOTOGRAF_GENISLIGI = 800
EN_FAZLA_DENEME = 3              # 429 (çok fazla istek) gelirse toplam en fazla 3 kez denenir
EN_FAZLA_TEKRAR_BEKLEMESI = 30   # sunucu bundan uzun bekleme isterse komut durur

# Tarif adıyla Türkçe Vikipedi başlığı farklıysa buraya yazılır.
# Örn. "Menemen" başlığı İzmir'in ilçesidir; yemeğin sayfası "Menemen (yemek)".
TURKCE_BASLIKLAR = {
    'Menemen': 'Menemen (yemek)',
    'Çoban Salata': 'Çoban salatası',
    'Sade Pilav': 'Pilav',
    'İmam Bayıldı': 'İmambayıldı',
}

# Türkçe Vikipedi'de bulunamazsa İngilizce Vikipedi'de aranacak adlar.
# Yeni tarif eklersen İngilizce adını buraya yazabilirsin; yazmazsan sadece Türkçe aranır.
INGILIZCE_ADLAR = {
    'Menemen': 'Menemen (food)',
    'Omlet': 'Omelette',
    'Çoban Salata': "Shepherd's salad",
    'Peynirli Makarna': 'Macaroni and cheese',
    'Fırın Patates': 'Baked potato',
    'Sade Pilav': 'Pilaf',
    'Kısır': 'Kısır',                      # Türkçe sayfada fotoğraf yok
    'Domates Çorbası': 'Tomato soup',
}

# Fotoğrafları tek tek kontrol edildi; Vikipedi'de bu yemeği doğru gösteren fotoğraf yok.
# Bunlar hiç aranmaz, emojiyle gösterilir. (Örn. "Green bean" sayfasında pişmiş yemek değil çiğ fasulye var.)
UYGUN_FOTOGRAF_YOK = {
    'Tavuk Sote',                 # Türkçe/İngilizce yemek sayfası yok
    'Nohut Yemeği',               # sadece bitki (nohut) sayfası var
    'Zeytinyağlı Taze Fasulye',   # sadece çiğ fasulye fotoğrafı var
    'Zeytinyağlı Pırasa',         # sadece çiğ pırasa fotoğrafı var
    'Şehriyeli Pilav',            # sayfa yok; "Pilav" fotoğrafı Sade Pilav'da kullanılıyor
    'Fırın Makarna',              # İngilizce sayfadaki kıymalı Fin güveci; bizim tarif beşamelli, etsiz
    'Patates Salatası',           # Türkçe sayfadaki pastırmalı Alman salatası; bizim tarif zeytinyağlı, etsiz
}

TURKCE_HARFLER = {'ç': 'c', 'ğ': 'g', 'ı': 'i', 'ö': 'o', 'ş': 's', 'ü': 'u'}


class BaglantiHatasi(Exception):
    """Vikipedi'ye ulaşılamadı (internet yok, zaman aşımı veya sunucu hatası)."""


def kullanici_ajani():
    """İsteklerde gönderilecek User-Agent. .env'de WIKI_ILETISIM varsa sonuna eklenir."""
    iletisim = os.getenv('WIKI_ILETISIM', '').strip()
    if iletisim == '':
        return KULLANICI_AJANI
    return KULLANICI_AJANI[:-1] + '; ' + iletisim + ')'


def istek_araligi():
    """İstekler arasında kaç saniye bekleneceğini döndürür."""
    if os.getenv('WIKI_ILETISIM', '').strip() == '':
        return ILETISIMSIZ_BEKLEME_SANIYE
    return BEKLEME_SANIYE


def _tekrar_bekleme_suresi(hata):
    """429 cevabındaki Retry-After başlığından kaç saniye bekleneceğini bulur (yoksa 5)."""
    if hata.headers is None:
        return 5
    deger = hata.headers.get('Retry-After', '5')
    if not deger.isdigit():
        return 5
    return int(deger)


def _istek_at(adres):
    """Adresi indirir ve baytları döndürür. Önce kısa bekler. Hata olursa BaglantiHatasi fırlatır.

    Vikipedi 429 (çok fazla istek) derse söylediği süre kadar bekleyip tekrar dener (toplam en fazla 3 deneme).
    """
    istek = urllib.request.Request(adres, headers={'User-Agent': kullanici_ajani()})
    for deneme in range(1, EN_FAZLA_DENEME + 1):
        time.sleep(istek_araligi())
        try:
            with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as cevap:
                return cevap.read()
        except urllib.error.HTTPError as hata:
            # Sunucu cevap verdi ama hata kodu döndü
            if hata.code == 429 and deneme < EN_FAZLA_DENEME:
                sure = _tekrar_bekleme_suresi(hata)
                if sure <= EN_FAZLA_TEKRAR_BEKLEMESI:   # daha uzun isterse erken denemeyiz, vazgeçeriz
                    time.sleep(sure)
                    continue
            raise BaglantiHatasi(f'Vikipedi {hata.code} hatası verdi ({adres}).')
        except (urllib.error.URLError, OSError):
            # Sunucuya hiç ulaşılamadı (internet yok, zaman aşımı)
            raise BaglantiHatasi('Vikipedi\'ye bağlanılamadı. İnternet bağlantını kontrol et.')


def api_adresi(site, parametreler):
    """Vikipedi API adresini kurar. site: 'tr' veya 'en'."""
    tum_parametreler = {'format': 'json', 'formatversion': '2'}
    tum_parametreler.update(parametreler)
    return f'https://{site}.wikipedia.org/w/api.php?' + urllib.parse.urlencode(tum_parametreler)


def _api_sorgusu(site, parametreler):
    """API'ye istek atar, JSON cevabı sözlük olarak döndürür."""
    return json.loads(_istek_at(api_adresi(site, parametreler)))


def sayfa_cevabini_ayristir(cevap):
    """Cevaptaki sayfalardan fotoğrafı olan ilkinin adını ve fotoğrafını çıkarır. Yoksa None."""
    sayfalar = cevap.get('query', {}).get('pages', [])
    for sayfa in sayfalar:
        if 'original' in sayfa and 'pageimage' in sayfa:
            return {
                'sayfa': sayfa['title'],
                'dosya': sayfa['pageimage'],
                'adres': sayfa['original']['source'],
            }
    return None   # sayfa yok ya da fotoğrafı yok


def baslik_yazimlari(ad):
    """Vikipedi başlıkları genelde ilk harf büyük, gerisi küçük yazılır: 'Peynirli Makarna' -> 'Peynirli makarna'.

    İki yazımı da döndürür (aynıysa tek).
    """
    kucuk_yazim = ad[0] + ad_duzenle(ad[1:])
    if kucuk_yazim == ad:
        return [ad]
    return [ad, kucuk_yazim]


def sayfa_bul(site, ad):
    """Sitede başlığı yemeğin adı olan sayfayı bulur ve ana fotoğrafını döndürür (yoksa None)."""
    cevap = _api_sorgusu(site, {
        'action': 'query',
        'titles': '|'.join(baslik_yazimlari(ad)),   # iki yazım tek istekte
        'redirects': '1',          # "Omelet" gibi yönlendirme sayfalarını asıl sayfaya götür
        'prop': 'pageimages',      # sayfanın ana fotoğrafı
        'piprop': 'original|name',
    })
    return sayfa_cevabini_ayristir(cevap)


def _html_temizle(metin):
    """Yazar alanındaki HTML etiketlerini siler: '<a href=..>Ali</a>' -> 'Ali'."""
    metin = re.sub(r'<[^>]+>', '', metin)
    return ' '.join(metin.split())


def lisans_cevabini_ayristir(cevap):
    """Dosya bilgisi cevabından dosya sayfası adresini, lisansı ve yazarı çıkarır."""
    sonuc = {'dosya_sayfasi': '', 'lisans': 'bilinmiyor', 'yazar': 'bilinmiyor'}
    sayfalar = cevap.get('query', {}).get('pages', [])
    if len(sayfalar) == 0 or 'imageinfo' not in sayfalar[0]:
        return sonuc

    bilgi = sayfalar[0]['imageinfo'][0]
    sonuc['dosya_sayfasi'] = bilgi.get('descriptionurl', '')
    meta = bilgi.get('extmetadata', {})
    if 'LicenseShortName' in meta:
        sonuc['lisans'] = _html_temizle(meta['LicenseShortName']['value'])
    if 'Artist' in meta:
        sonuc['yazar'] = _html_temizle(meta['Artist']['value'])
    return sonuc


def lisans_bilgisi(site, dosya_adi):
    """Fotoğrafın dosya sayfasını, lisansını ve yazarını Vikipedi API'sinden alır."""
    cevap = _api_sorgusu(site, {
        'action': 'query',
        'titles': 'File:' + dosya_adi,
        'prop': 'imageinfo',
        'iiprop': 'url|extmetadata',
    })
    return lisans_cevabini_ayristir(cevap)


def tarif_fotografini_bul(tarif_adi):
    """Önce Türkçe, sonra İngilizce Vikipedi'de arar; fotoğrafı 800 px'e küçültür.

    Bulursa sözlük döndürür: site, sayfa, dosya, adres, jpeg (baytlar), dosya_sayfasi, lisans, yazar.
    Hiçbir yerde bulamazsa ya da tarif UYGUN_FOTOGRAF_YOK listesindeyse None. İnternet yoksa BaglantiHatasi fırlatır.
    """
    if tarif_adi in UYGUN_FOTOGRAF_YOK:
        return None   # internete hiç çıkmadan: bu tarif emojiyle kalır

    turkce_baslik = TURKCE_BASLIKLAR.get(tarif_adi, tarif_adi)
    denemeler = [('tr', turkce_baslik)]
    if tarif_adi in INGILIZCE_ADLAR:
        denemeler.append(('en', INGILIZCE_ADLAR[tarif_adi]))

    for site, arama in denemeler:
        bulunan = sayfa_bul(site, arama)
        if bulunan is None:
            continue   # bu sitede fotoğraf yok, sıradakini dene

        try:
            bulunan['jpeg'] = goruntu_isleme.genislige_kucult(_istek_at(bulunan['adres']), FOTOGRAF_GENISLIGI)
        except ValueError:
            continue   # SVG çizim gibi okunamayan dosya: sıradaki siteyi dene

        bulunan['site'] = site
        bulunan.update(lisans_bilgisi(site, bulunan['dosya']))
        return bulunan
    return None


def dosya_adi_yap(tarif_adi):
    """Tarif adından dosya adı üretir: 'Çoban Salata' -> 'coban-salata.jpg'."""
    sonuc = ''
    for harf in ad_duzenle(tarif_adi):
        if harf in TURKCE_HARFLER:
            harf = TURKCE_HARFLER[harf]
        if harf.isascii() and harf.isalnum():
            sonuc = sonuc + harf
        elif not sonuc.endswith('-'):
            sonuc = sonuc + '-'    # boşluk ve işaretler tek tire olur
    sonuc = sonuc.strip('-')
    if sonuc == '':
        sonuc = 'tarif'
    return sonuc + '.jpg'


def _hucre(metin):
    """Markdown tablosunu bozmasın diye metindeki '|' işaretini değiştirir."""
    return metin.replace('|', '/')


def _dosya_sayfasi_adi(adres):
    """Dosya sayfası adresinden okunur dosya adı çıkarır: '.../File:Pilav%C4%B1.jpg' -> 'Pilavı.jpg'."""
    son_parca = adres.rsplit('/', 1)[-1]
    return urllib.parse.unquote(son_parca).replace('File:', '')


ELLE_EKLENDI_NOTU = 'elle eklendi (Vikipedi/Pexels)'   # kendi eklediğimiz fotoğrafların kaynak notu


def kaynak_tablosu(tarifler, tarih):
    """docs/fotograf_kaynaklari.md içeriğini veritabanındaki tariflerden üretir (fotoğrafı olsun olmasın hepsi)."""
    satirlar = [
        '# Tarif fotoğraflarının kaynakları',
        '',
        'Fotoğraflar `python manage.py fotograf_indir` komutuyla Vikipedi\'den (önce Türkçe, bulunamazsa '
        'İngilizce) indirildi, 800 piksel genişliğe küçültüldü ve `dolap/static/dolap/tarifler/` klasörüne '
        'kaydedildi. Hepsi özgür lisanslıdır; tarif sayfasında fotoğrafın altında yazar ve lisans gösterilir.',
        '',
        'Fotoğrafı olmayan tariflerde emoji gösterilir: ya Vikipedi\'de bulunamadı ya da bulunan fotoğraf '
        'yemeği doğru göstermediği için kullanılmadı (`dolap/moduller/vikipedi.py` → `UYGUN_FOTOGRAF_YOK`).',
        '',
        f'Son güncelleme: {tarih}',
        '',
        '| Tarif | Dosya | Dosya sayfası | Yazar | Lisans |',
        '|---|---|---|---|---|',
    ]
    for tarif in tarifler:
        if tarif.fotograf == '':
            satirlar.append(f'| {_hucre(tarif.ad)} | — | Fotoğraf yok (emoji gösterilir) | — | — |')
            continue
        dosya = tarif.fotograf.rsplit('/', 1)[-1]
        if tarif.fotograf_kaynak == '':
            # Elle eklenen fotoğrafın Vikipedi dosya sayfası yok: bağlantı yerine not yazılır
            kaynak_hucresi = ELLE_EKLENDI_NOTU
        else:
            kaynak_hucresi = f'[{_hucre(_dosya_sayfasi_adi(tarif.fotograf_kaynak))}]({tarif.fotograf_kaynak})'
        satirlar.append(
            f'| {_hucre(tarif.ad)} | `{dosya}` '
            f'| {_hucre(kaynak_hucresi)} '
            f'| {_hucre(tarif.fotograf_yazar)} | {_hucre(tarif.fotograf_lisans)} |'
        )
    return '\n'.join(satirlar) + '\n'
