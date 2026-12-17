# Yönetim komutu: malzeme görsellerini Microsoft Fluent Emoji (3D, MIT lisansı) deposundan indirir
# (internet gerekir; site ise internetsiz çalışır). Kullanım: python manage.py malzeme_gorselleri_indir
# Hangi malzemenin hangi görseli alacağı moduller/gorsel.py içindeki MALZEMELER sözlüğündedir.
# Her görsel 128x128 PNG'ye küçültülür (OpenCV) ve static/dolap/malzemeler/ içine kaydedilir; lisans dosyası da oraya
# konur. Eski (artık kullanılmayan) görseller silinir. Zaten inen dosya tekrar indirilmez.
# Kaynak listesi docs/fotograf_kaynaklari.md dosyasının sonuna yazılır.
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import cv2
import numpy as np
from django.conf import settings
from django.core.management.base import BaseCommand

from dolap.moduller import gorsel

BASLIK = '## Malzeme görselleri'
KUCUK_BOYUT = 128


def adresten_oku(adres):
    """Adresi indirir. 404 ise None; geçici hatada 3 kez dener, olmazsa None."""
    adres = urllib.parse.quote(adres, safe=':/')   # klasör adlarındaki boşluklar için
    istek = urllib.request.Request(adres, headers={'User-Agent': 'dolapta-ne-var-ders-projesi'})
    for deneme in range(3):
        try:
            with urllib.request.urlopen(istek, timeout=20) as cevap:
                return cevap.read()
        except urllib.error.HTTPError as hata:
            if hata.code == 404:
                return None
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(1.5)
    return None


def kucult(veri):
    """PNG baytlarını 128x128'e küçültüp yine PNG baytları olarak döndürür (saydamlık korunur)."""
    resim = cv2.imdecode(np.frombuffer(veri, np.uint8), cv2.IMREAD_UNCHANGED)
    if resim is None:
        return None
    kucuk = cv2.resize(resim, (KUCUK_BOYUT, KUCUK_BOYUT), interpolation=cv2.INTER_AREA)
    tamam, kodlanmis = cv2.imencode('.png', kucuk)
    return kodlanmis.tobytes()


class Command(BaseCommand):
    help = "Malzeme görsellerini Microsoft Fluent Emoji (3D) setinden indirir."

    def handle(self, *args, **secenekler):
        klasor = os.path.join(settings.BASE_DIR, 'dolap', 'static', 'dolap', 'malzemeler')
        os.makedirs(klasor, exist_ok=True)

        # 1. Kullanılan her Fluent görselini indir
        inenler = []
        bulunamayanlar = []
        for fluent_adi in gorsel.kullanilan_gorseller():
            yol = os.path.join(klasor, gorsel.gorsel_dosya_adi(fluent_adi))
            if not os.path.exists(yol):
                veri = adresten_oku(gorsel.fluent_adresi(fluent_adi))
                kucuk = kucult(veri) if veri else None
                if kucuk is None:
                    bulunamayanlar.append(fluent_adi)
                    self.stdout.write(f'  [yok]  {fluent_adi}')
                    continue
                with open(yol, 'wb') as f:
                    f.write(kucuk)
                self.stdout.write(f'  [tamam] {fluent_adi}')
            inenler.append(fluent_adi)

        # 2. Lisans dosyası
        lisans = os.path.join(klasor, 'LICENSE')
        if not os.path.exists(lisans):
            veri = adresten_oku(gorsel.FLUENT_LISANS_ADRESI)
            if veri:
                with open(lisans, 'wb') as f:
                    f.write(veri)

        # 3. Artık kullanılmayan eski görselleri sil
        gerekli = {gorsel.gorsel_dosya_adi(ad) for ad in inenler}
        silinen = 0
        for dosya in os.listdir(klasor):
            if dosya != 'LICENSE' and dosya not in gerekli:
                os.remove(os.path.join(klasor, dosya))
                silinen += 1

        self.kaynaklari_yaz(bulunamayanlar)
        self.stdout.write(f'Bitti: {len(inenler)} görsel var, {len(bulunamayanlar)} bulunamadı, {silinen} eski dosya silindi.')

    def kaynaklari_yaz(self, bulunamayanlar):
        """docs/fotograf_kaynaklari.md içindeki 'Malzeme görselleri' bölümünü yeniden yazar."""
        yol = os.path.join(settings.BASE_DIR, 'docs', 'fotograf_kaynaklari.md')
        with open(yol, encoding='utf-8') as f:
            metin = f.read()
        if BASLIK in metin:
            metin = metin[:metin.index(BASLIK)].rstrip() + '\n'

        bolum = [
            '', BASLIK, '',
            "Malzeme görselleri **Microsoft Fluent Emoji (3D)** setindendir "
            "([microsoft/fluentui-emoji](https://github.com/microsoft/fluentui-emoji), **MIT lisansı**; lisans metni "
            "`dolap/static/dolap/malzemeler/LICENSE` dosyasındadır). Görseller "
            "`https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/<Klasör adı>/3D/<dosya>_3d.png` "
            "adresinden `python manage.py malzeme_gorselleri_indir` komutuyla indirilir, 128x128 piksel PNG'ye küçültülür "
            "ve `dolap/static/dolap/malzemeler/` klasörüne kaydedilir. Hangi malzemenin hangi görseli aldığı "
            "`dolap/moduller/gorsel.py` içindeki `MALZEMELER` sözlüğündedir. Domuz ürünü çağrıştıran görsel (Bacon) "
            "kullanılmadı. Fluent'te karşılığı olmayan malzemeler kategori görselini alır.",
            '',
            '| Malzeme | Kategori | Fluent görseli | Dosya |', '|---|---|---|---|',
        ]
        for ad, (kategori, fluent_adi) in gorsel.MALZEMELER.items():
            gercek = gorsel.fluent_adi_bul(ad)
            ek = '' if fluent_adi is not None else ' (kategori görseli)'
            bolum.append(f'| {ad} | {kategori} | {gercek}{ek} | `{gorsel.gorsel_dosya_adi(gercek)}` |')
        bolum.append('')
        bolum.append('Kategori görselleri: ' + ', '.join(
            f'{kategori} → {ad}' for kategori, ad in gorsel.KATEGORI_GORSELLERI.items()) + '.')
        if bulunamayanlar:
            bolum.append('')
            bolum.append('İndirilemeyenler (çizgi ikon gösterilir): ' + ', '.join(bulunamayanlar) + '.')
        with open(yol, 'w', encoding='utf-8') as f:
            f.write(metin + '\n'.join(bolum) + '\n')
