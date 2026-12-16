# Tüm testler. Çalıştırmak için: python manage.py test
# Bölümler: birimler/stok (Faz 1), kalori (Faz 2), tarif eşleştirme (Faz 3), yemeği yaptım (Faz 4),
# fotoğraftan ekleme (Faz 5). Gemini testleri gerçek API'yi ÇAĞIRMAZ; istemci unittest.mock ile taklit edilir.
import os
from io import StringIO
from unittest import mock

import cv2
import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Malzeme, StokKalemi, Tarif, TarifMalzemesi, ad_gorunumu
from .moduller import birimler, goruntu_isleme, kalori, stok, tanima_api, tarif_eslestirme


class BirimlerTesti(TestCase):
    def setUp(self):
        self.yumurta = Malzeme.objects.create(ad='yumurta', varsayilan_birim='adet', adet_gram=50)
        self.peynir = Malzeme.objects.create(ad='peynir', varsayilan_birim='gram')

    def test_adet_grama_cevrilir(self):
        self.assertEqual(birimler.gram_cinsinden(self.yumurta, 3, 'adet'), 150)

    def test_gram_aynen_kalir(self):
        self.assertEqual(birimler.gram_cinsinden(self.peynir, 200, 'gram'), 200)

    def test_adet_gram_bilinmiyorsa_hata(self):
        with self.assertRaises(ValueError):
            birimler.gram_cinsinden(self.peynir, 1, 'adet')

    def test_gramdan_adede_cevrilir(self):
        self.assertEqual(birimler.birime_cevir(self.yumurta, 100, 'gram', 'adet'), 2)

    def test_miktar_yazisi(self):
        self.assertEqual(birimler.miktar_yazisi(2.0, 'adet'), '2 adet')
        self.assertEqual(birimler.miktar_yazisi(150, 'gram'), '150 g')
        self.assertEqual(birimler.miktar_yazisi(150.5, 'gram'), '150.5 g')


class StokTesti(TestCase):
    def test_elle_ekleme(self):
        stok.stoga_ekle('Soğan', 1, 'adet')
        kalem = StokKalemi.objects.get()
        self.assertEqual(kalem.malzeme.ad, 'soğan')
        self.assertEqual(kalem.miktar, 1)

    def test_ad_kucuk_harf_ve_bosluksuz(self):
        stok.stoga_ekle('  ISPANAK ', 1, 'adet')
        self.assertTrue(Malzeme.objects.filter(ad='ıspanak').exists())

    def test_ayni_malzeme_miktari_toplanir(self):
        stok.stoga_ekle('soğan', 1, 'adet')
        stok.stoga_ekle('Soğan', 2, 'adet')
        self.assertEqual(StokKalemi.objects.count(), 1)
        self.assertEqual(StokKalemi.objects.get().miktar, 3)

    def test_farkli_birim_stogun_birimine_cevrilir(self):
        Malzeme.objects.create(ad='yumurta', varsayilan_birim='adet', adet_gram=50)
        stok.stoga_ekle('yumurta', 2, 'adet')
        stok.stoga_ekle('yumurta', 100, 'gram')   # 100 g = 2 adet
        kalem = StokKalemi.objects.get()
        self.assertEqual(kalem.birim, 'adet')
        self.assertEqual(kalem.miktar, 4)

    def test_gramla_ekleme(self):
        stok.stoga_ekle('makarna', 250, 'gram')
        kalem = StokKalemi.objects.get()
        self.assertEqual((kalem.miktar, kalem.birim), (250, 'gram'))

    def test_gecersiz_miktar_hata_verir(self):
        with self.assertRaises(ValueError):
            stok.stoga_ekle('soğan', 0, 'adet')
        self.assertEqual(StokKalemi.objects.count(), 0)

    def test_duzenleme(self):
        kalem = stok.stoga_ekle('soğan', 1, 'adet')
        stok.stok_guncelle(kalem, 5, 'adet')
        kalem.refresh_from_db()
        self.assertEqual(kalem.miktar, 5)

    def test_silme(self):
        kalem = stok.stoga_ekle('soğan', 1, 'adet')
        stok.stok_sil(kalem)
        self.assertEqual(StokKalemi.objects.count(), 0)
        self.assertTrue(Malzeme.objects.filter(ad='soğan').exists())

    def test_liste_ada_gore_sirali(self):
        stok.stoga_ekle('yumurta', 1, 'adet')
        stok.stoga_ekle('domates', 1, 'adet')
        adlar = [k.malzeme.ad for k in stok.stok_listesi()]
        self.assertEqual(adlar, ['domates', 'yumurta'])


class SayfaTesti(TestCase):
    def test_stok_sayfasi_aciliyor(self):
        stok.stoga_ekle('soğan', 2, 'adet')
        yanit = self.client.get(reverse('stok_sayfasi'))
        self.assertContains(yanit, 'Soğan')

    def test_sil_get_ile_silmez_post_ile_siler(self):
        kalem = stok.stoga_ekle('soğan', 2, 'adet')
        adres = reverse('stok_sil', args=[kalem.pk])
        self.client.get(adres)
        self.assertEqual(StokKalemi.objects.count(), 1)
        self.client.post(adres)
        self.assertEqual(StokKalemi.objects.count(), 0)

    def test_form_ile_ekleme(self):
        self.client.post(reverse('stok_ekle'), {'ad': 'makarna', 'miktar': '250', 'birim': 'gram'})
        self.assertEqual(StokKalemi.objects.get().miktar, 250)


# ---------- Faz 2: kalori ----------


class KaloriTesti(TestCase):
    def setUp(self):
        self.yumurta = Malzeme.objects.create(ad='yumurta', adet_gram=50, kalori_100g=143)
        self.makarna = Malzeme.objects.create(ad='makarna', varsayilan_birim='gram', kalori_100g=371)
        self.sirli = Malzeme.objects.create(ad='gizem')   # kalori verisi yok

    def test_gram_girisinde_hesap(self):
        self.assertEqual(kalori.tahmini_kalori(self.makarna, 200, 'gram'), 742)

    def test_adet_girisinde_ortalama_gramajla_hesap(self):
        # 2 yumurta = 100 g -> 143 kcal
        self.assertEqual(kalori.tahmini_kalori(self.yumurta, 2, 'adet'), 143)

    def test_sonuc_tam_sayiya_yuvarlanir(self):
        self.assertEqual(kalori.tahmini_kalori(self.yumurta, 1, 'adet'), 72)   # 71.5

    def test_veri_yoksa_none(self):
        self.assertIsNone(kalori.tahmini_kalori(self.sirli, 100, 'gram'))

    def test_adet_gram_bilinmiyorsa_none(self):
        self.assertIsNone(kalori.tahmini_kalori(self.makarna, 1, 'adet'))

    def test_miktar_degisince_kcal_degisir(self):
        self.assertNotEqual(kalori.tahmini_kalori(self.yumurta, 2, 'adet'),
                            kalori.tahmini_kalori(self.yumurta, 4, 'adet'))

    def test_toplam_verisizleri_atlar(self):
        stok.stoga_ekle('yumurta', 2, 'adet')
        stok.stoga_ekle('gizem', 100, 'gram')
        self.assertEqual(kalori.toplam_kalori(stok.stok_listesi()), 143)


class KaloriSayfaTesti(TestCase):
    def test_stok_sayfasinda_kcal_ve_toplam(self):
        Malzeme.objects.create(ad='yumurta', adet_gram=50, kalori_100g=143)
        stok.stoga_ekle('yumurta', 2, 'adet')
        yanit = self.client.get(reverse('stok_sayfasi'))
        self.assertContains(yanit, 'Tahmini kcal')
        self.assertContains(yanit, '143 kcal')
        self.assertContains(yanit, 'Toplam tahmini kalori')

    def test_veri_yok_yazar(self):
        stok.stoga_ekle('gizem', 1, 'adet')
        self.assertContains(self.client.get(reverse('stok_sayfasi')), 'veri yok')

    def test_duzenleme_malzeme_bilgisini_degistirir(self):
        kalem = stok.stoga_ekle('yumurta', 2, 'adet')
        self.client.post(reverse('stok_duzenle', args=[kalem.pk]),
                         {'miktar': '3', 'birim': 'adet', 'adet_gram': '60', 'kalori_100g': '150'})
        kalem.refresh_from_db()
        self.assertEqual(kalem.miktar, 3)
        self.assertEqual(kalem.malzeme.adet_gram, 60)
        self.assertEqual(kalem.malzeme.kalori_100g, 150)


class AdGorunumuTesti(TestCase):
    def test_bas_harf_buyur(self):
        self.assertEqual(ad_gorunumu('domates'), 'Domates')
        self.assertEqual(ad_gorunumu('ışık'), 'Işık')
        self.assertEqual(ad_gorunumu('incir'), 'İncir')

    def test_liste_buyuk_harfli_gosterir_veritabani_kucuk_kalir(self):
        stok.stoga_ekle('domates', 1, 'adet')
        self.assertContains(self.client.get(reverse('stok_sayfasi')), 'Domates')
        self.assertEqual(Malzeme.objects.get().ad, 'domates')


# ---------- Faz 3: tarif önerisi ----------


class TarifEslestirmeTesti(TestCase):
    def setUp(self):
        self.yumurta = Malzeme.objects.create(ad='yumurta', adet_gram=50)
        self.domates = Malzeme.objects.create(ad='domates', adet_gram=120)
        self.peynir = Malzeme.objects.create(ad='peynir', varsayilan_birim='gram')

        self.menemen = Tarif.objects.create(ad='Menemen', yapilis='...')
        TarifMalzemesi.objects.create(tarif=self.menemen, malzeme=self.yumurta, miktar=2, birim='adet')
        TarifMalzemesi.objects.create(tarif=self.menemen, malzeme=self.domates, miktar=2, birim='adet')

        self.omlet = Tarif.objects.create(ad='Omlet', yapilis='...')
        TarifMalzemesi.objects.create(tarif=self.omlet, malzeme=self.yumurta, miktar=3, birim='adet')
        TarifMalzemesi.objects.create(tarif=self.omlet, malzeme=self.peynir, miktar=50, birim='gram')

    def test_tum_malzeme_varken_yapilabilir(self):
        stok.stoga_ekle('yumurta', 2, 'adet')
        stok.stoga_ekle('domates', 3, 'adet')
        self.assertEqual(tarif_eslestirme.eksikleri_bul(self.menemen, stok.stok_sozlugu()), [])

    def test_adet_eksik_miktari(self):
        stok.stoga_ekle('yumurta', 1, 'adet')
        stok.stoga_ekle('domates', 2, 'adet')
        eksikler = tarif_eslestirme.eksikleri_bul(self.menemen, stok.stok_sozlugu())
        self.assertEqual(len(eksikler), 1)
        self.assertEqual(eksikler[0]['ad'], 'yumurta')
        self.assertEqual(eksikler[0]['eksik'], 1)
        self.assertEqual(eksikler[0]['stokta'], 1)
        self.assertEqual(eksikler[0]['gereken'], 2)
        self.assertEqual(eksikler[0]['birim'], 'adet')

    def test_stokta_hic_yoksa_tamami_eksik(self):
        stok.stoga_ekle('domates', 2, 'adet')
        eksikler = tarif_eslestirme.eksikleri_bul(self.menemen, stok.stok_sozlugu())
        self.assertEqual(eksikler[0]['eksik'], 2)
        self.assertEqual(eksikler[0]['stokta'], 0)

    def test_gram_eksik_miktari(self):
        stok.stoga_ekle('yumurta', 3, 'adet')
        stok.stoga_ekle('peynir', 20, 'gram')
        eksikler = tarif_eslestirme.eksikleri_bul(self.omlet, stok.stok_sozlugu())
        self.assertEqual(eksikler[0]['ad'], 'peynir')
        self.assertEqual(eksikler[0]['eksik'], 30)
        self.assertEqual(eksikler[0]['birim'], 'gram')

    def test_adet_tarif_gram_stok_karsilastirmasi(self):
        # Stokta 100 g yumurta = 2 adet: Menemen için yeterli
        StokKalemi.objects.create(malzeme=self.yumurta, miktar=100, birim='gram')
        stok.stoga_ekle('domates', 2, 'adet')
        self.assertEqual(tarif_eslestirme.eksikleri_bul(self.menemen, stok.stok_sozlugu()), [])

    def test_kesirli_adet_eksigi_yukari_yuvarlanir(self):
        # Stokta 40 g yumurta (0.8 adet), gereken 2 adet -> 1.2 adet eksik -> 2 adet
        StokKalemi.objects.create(malzeme=self.yumurta, miktar=40, birim='gram')
        stok.stoga_ekle('domates', 2, 'adet')
        eksikler = tarif_eslestirme.eksikleri_bul(self.menemen, stok.stok_sozlugu())
        self.assertEqual(eksikler[0]['eksik'], 2)

    def test_siralama_yapilabilenler_once(self):
        stok.stoga_ekle('yumurta', 3, 'adet')
        stok.stoga_ekle('peynir', 100, 'gram')
        # Omlet yapılabilir, Menemen'de domates eksik
        sonuclar = tarif_eslestirme.tarifleri_sirala([self.menemen, self.omlet], stok.stok_sozlugu())
        self.assertEqual(sonuclar[0]['tarif'].ad, 'Omlet')
        self.assertEqual(sonuclar[0]['eksikler'], [])
        self.assertEqual(sonuclar[1]['tarif'].ad, 'Menemen')

    def test_siralama_eksigi_az_olan_once(self):
        stok.stoga_ekle('domates', 2, 'adet')
        # Menemen: 1 eksik (yumurta), Omlet: 2 eksik (yumurta, peynir)
        sonuclar = tarif_eslestirme.tarifleri_sirala([self.omlet, self.menemen], stok.stok_sozlugu())
        self.assertEqual([s['tarif'].ad for s in sonuclar], ['Menemen', 'Omlet'])

    def test_oneri_cumlesi_tek_eksik(self):
        eksikler = [{'ad': 'yumurta', 'eksik': 2, 'birim': 'adet'}]
        self.assertEqual(tarif_eslestirme.oneri_cumlesi(self.menemen, eksikler),
                         '2 adet yumurta alırsan Menemen yapabilirsin.')

    def test_oneri_cumlesi_iki_eksik(self):
        eksikler = [{'ad': 'yumurta', 'eksik': 2, 'birim': 'adet'},
                    {'ad': 'peynir', 'eksik': 50, 'birim': 'gram'}]
        self.assertEqual(tarif_eslestirme.oneri_cumlesi(self.omlet, eksikler),
                         '2 adet yumurta ve 50 g peynir alırsan Omlet yapabilirsin.')

    def test_oneri_cumlesi_uc_eksik(self):
        eksikler = [{'ad': 'a', 'eksik': 1, 'birim': 'adet'},
                    {'ad': 'b', 'eksik': 2, 'birim': 'adet'},
                    {'ad': 'c', 'eksik': 3, 'birim': 'gram'}]
        self.assertEqual(tarif_eslestirme.oneri_cumlesi(self.omlet, eksikler),
                         '1 adet a, 2 adet b ve 3 g c alırsan Omlet yapabilirsin.')


class TarifSayfaTesti(TestCase):
    fixtures = ['demo']

    def test_demo_stokla_menemen_yapilabilir(self):
        yanit = self.client.get(reverse('tarifler_sayfasi'))
        yapilabilenler = [k['tarif'].ad for k in yanit.context['yapilabilenler']]
        self.assertIn('Menemen', yapilabilenler)

    def test_yumurta_silinince_menemen_alta_iner(self):
        StokKalemi.objects.get(malzeme__ad='yumurta').delete()
        yanit = self.client.get(reverse('tarifler_sayfasi'))
        alisverisle = [k['tarif'].ad for k in yanit.context['alisverisle']]
        self.assertIn('Menemen', alisverisle)
        self.assertContains(yanit, '2 adet yumurta alırsan Menemen yapabilirsin.')

    def test_detay_sayfasi_var_yok_isareti(self):
        menemen = Tarif.objects.get(ad='Menemen')
        StokKalemi.objects.get(malzeme__ad='yumurta').delete()
        yanit = self.client.get(reverse('tarif_detay', args=[menemen.pk]))
        self.assertContains(yanit, 'Yumurta')      # ad_gorunumu ile büyük harf
        self.assertContains(yanit, '✗ 2 adet eksik')
        self.assertContains(yanit, '✓ var')
        self.assertContains(yanit, 'Yapılışı')


class GramajBilinmiyorTesti(TestCase):
    """Adetli malzemenin gramı bilinmiyorsa sayfa çökmemeli, sadece o tarif uyarı göstermeli."""
    fixtures = ['demo']

    def setUp(self):
        gizem = Malzeme.objects.create(ad='gizem', adet_gram=0)   # 1 adetin gramı bilinmiyor
        self.gizemli = Tarif.objects.create(ad='Gizemli Tarif', yapilis='...')
        TarifMalzemesi.objects.create(tarif=self.gizemli, malzeme=gizem, miktar=1, birim='adet')

    def test_siralama_hatali_tarifi_isaretler_ve_sona_koyar(self):
        sonuclar = tarif_eslestirme.tarifleri_sirala(Tarif.objects.all(), stok.stok_sozlugu())
        self.assertEqual(sonuclar[-1]['tarif'].ad, 'Gizemli Tarif')
        self.assertIn('bilinmiyor', sonuclar[-1]['hata'])
        for sonuc in sonuclar[:-1]:
            self.assertEqual(sonuc['hata'], '')

    def test_tarifler_sayfasi_cokmez_digerleri_normal(self):
        yanit = self.client.get(reverse('tarifler_sayfasi'))
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Gramaj bilinmiyor')
        yapilabilenler = [k['tarif'].ad for k in yanit.context['yapilabilenler']]
        self.assertIn('Menemen', yapilabilenler)
        self.assertContains(yanit, '1 adet yumurta alırsan Omlet yapabilirsin.')

    def test_detay_sayfasi_cokmez(self):
        yanit = self.client.get(reverse('tarif_detay', args=[self.gizemli.pk]))
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Gramaj bilinmiyor')


# ---------- Faz 4: yemeği yaptım ----------
class TariftenDusmeTesti(TestCase):
    def setUp(self):
        self.yumurta = Malzeme.objects.create(ad='yumurta', adet_gram=50)
        self.domates = Malzeme.objects.create(ad='domates', adet_gram=120)
        self.yag = Malzeme.objects.create(ad='zeytinyağı', varsayilan_birim='gram')

        self.menemen = Tarif.objects.create(ad='Menemen', yapilis='...')
        TarifMalzemesi.objects.create(tarif=self.menemen, malzeme=self.yumurta, miktar=2, birim='adet')
        TarifMalzemesi.objects.create(tarif=self.menemen, malzeme=self.domates, miktar=2, birim='adet')
        TarifMalzemesi.objects.create(tarif=self.menemen, malzeme=self.yag, miktar=10, birim='gram')

    def _miktar(self, ad):
        return StokKalemi.objects.get(malzeme__ad=ad).miktar

    def test_basarili_dusme_miktarlar_tam_dogru(self):
        stok.stoga_ekle('yumurta', 5, 'adet')
        stok.stoga_ekle('domates', 3, 'adet')
        stok.stoga_ekle('zeytinyağı', 250, 'gram')
        self.assertEqual(stok.tariften_dus(self.menemen), (True, []))
        self.assertEqual(self._miktar('yumurta'), 3)
        self.assertEqual(self._miktar('domates'), 1)       # 3 - 2 = 1
        self.assertEqual(self._miktar('zeytinyağı'), 240)

    def test_adet_tarif_gram_stoktan_dogru_duser(self):
        StokKalemi.objects.create(malzeme=self.yumurta, miktar=300, birim='gram')   # 6 yumurta
        stok.stoga_ekle('domates', 2, 'adet')
        stok.stoga_ekle('zeytinyağı', 10, 'gram')
        basarili, eksikler = stok.tariften_dus(self.menemen)
        self.assertTrue(basarili)
        kalem = StokKalemi.objects.get(malzeme=self.yumurta)
        self.assertEqual(kalem.birim, 'gram')
        self.assertEqual(kalem.miktar, 200)   # 300 g - 2 adet x 50 g

    def test_sifira_inen_kayit_silinir(self):
        stok.stoga_ekle('yumurta', 2, 'adet')
        stok.stoga_ekle('domates', 2, 'adet')
        stok.stoga_ekle('zeytinyağı', 10, 'gram')
        stok.tariften_dus(self.menemen)
        self.assertEqual(StokKalemi.objects.count(), 0)

    def test_eksik_varken_hicbir_stok_degismez(self):
        stok.stoga_ekle('yumurta', 1, 'adet')        # 2 lazım: eksik
        stok.stoga_ekle('domates', 3, 'adet')
        stok.stoga_ekle('zeytinyağı', 250, 'gram')
        once = list(StokKalemi.objects.order_by('pk').values_list('pk', 'miktar', 'birim'))

        basarili, eksikler = stok.tariften_dus(self.menemen)

        self.assertFalse(basarili)
        self.assertEqual(eksikler[0]['ad'], 'yumurta')
        self.assertEqual(eksikler[0]['eksik'], 1)
        sonra = list(StokKalemi.objects.order_by('pk').values_list('pk', 'miktar', 'birim'))
        self.assertEqual(once, sonra)

    def test_gramaj_bilinmiyorsa_hata_ve_stok_degismez(self):
        gizem = Malzeme.objects.create(ad='gizem', adet_gram=0)
        TarifMalzemesi.objects.create(tarif=self.menemen, malzeme=gizem, miktar=1, birim='adet')
        stok.stoga_ekle('yumurta', 5, 'adet')
        with self.assertRaises(ValueError):
            stok.tariften_dus(self.menemen)
        self.assertEqual(self._miktar('yumurta'), 5)


class YemegiYaptimSayfaTesti(TestCase):
    fixtures = ['demo']

    def setUp(self):
        self.menemen = Tarif.objects.get(ad='Menemen')
        self.adres = reverse('yemegi_yaptim', args=[self.menemen.pk])

    def test_basarili_post_stoga_yonlendirir_ve_dusurur(self):
        yanit = self.client.post(self.adres, follow=True)
        self.assertRedirects(yanit, reverse('stok_sayfasi'))
        self.assertContains(yanit, 'Afiyet olsun! Stok güncellendi.')
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='domates').miktar, 1)
        self.assertFalse(StokKalemi.objects.filter(malzeme__ad='yumurta').exists())   # 2 - 2 = 0

    def test_eksikken_post_eksikleri_gosterir_stok_degismez(self):
        StokKalemi.objects.filter(malzeme__ad='yumurta').update(miktar=1)
        once = list(StokKalemi.objects.order_by('pk').values_list('pk', 'miktar'))
        yanit = self.client.post(self.adres)
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'eksik-listesi')
        self.assertContains(yanit, 'Yumurta: 1 adet eksik')
        self.assertEqual(once, list(StokKalemi.objects.order_by('pk').values_list('pk', 'miktar')))

    def test_get_ile_stok_degismez(self):
        once = list(StokKalemi.objects.order_by('pk').values_list('pk', 'miktar'))
        self.client.get(self.adres)
        self.assertEqual(once, list(StokKalemi.objects.order_by('pk').values_list('pk', 'miktar')))

    def test_detayda_dugme_var(self):
        self.assertContains(self.client.get(reverse('tarif_detay', args=[self.menemen.pk])), 'Yemeği yaptım')


# ---------- Faz 5: fotoğraftan ekleme (gerçek API ÇAĞRILMAZ) ----------


def _sahte_fotograf(genislik, yukseklik):
    """numpy ile düz renkli sahte bir resim üretir ve PNG baytı olarak döndürür."""
    resim = np.full((yukseklik, genislik, 3), 200, dtype=np.uint8)
    basarili, kodlanmis = cv2.imencode('.png', resim)
    return kodlanmis.tobytes()


class GoruntuIslemeTesti(TestCase):
    def _boyut(self, jpeg):
        resim = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        return resim.shape[1], resim.shape[0]   # (genişlik, yükseklik)

    def test_buyuk_resim_1024_uzun_kenara_iner(self):
        jpeg = goruntu_isleme.fotografi_hazirla(_sahte_fotograf(3000, 2000))
        self.assertEqual(self._boyut(jpeg), (1024, 683))   # oran korunur

    def test_dikey_resimde_de_uzun_kenar_1024(self):
        jpeg = goruntu_isleme.fotografi_hazirla(_sahte_fotograf(2000, 3000))
        self.assertEqual(self._boyut(jpeg), (683, 1024))

    def test_kucuk_resim_buyutulmez(self):
        jpeg = goruntu_isleme.fotografi_hazirla(_sahte_fotograf(800, 600))
        self.assertEqual(self._boyut(jpeg), (800, 600))

    def test_cikti_jpeg(self):
        jpeg = goruntu_isleme.fotografi_hazirla(_sahte_fotograf(100, 100))
        self.assertEqual(jpeg[:2], b'\xff\xd8')   # JPEG dosyaları bu iki baytla başlar

    def test_bozuk_bayt_hata_verir(self):
        with self.assertRaises(ValueError):
            goruntu_isleme.fotografi_hazirla(b'bu bir resim degil')

    def test_bos_bayt_hata_verir(self):
        with self.assertRaises(ValueError):
            goruntu_isleme.fotografi_hazirla(b'')


class CevapAyristirmaTesti(TestCase):
    def test_gecerli_json(self):
        metin = '[{"ad": "soğan", "miktar": 2, "birim": "adet"}, {"ad": "peynir", "miktar": 250, "birim": "gram"}]'
        self.assertEqual(tanima_api.cevabi_ayristir(metin), [
            {'ad': 'soğan', 'miktar': 2.0, 'birim': 'adet'},
            {'ad': 'peynir', 'miktar': 250.0, 'birim': 'gram'},
        ])

    def test_bozuk_json(self):
        with self.assertRaises(tanima_api.TanimaHatasi):
            tanima_api.cevabi_ayristir('[{"ad": "soğan", ')

    def test_liste_olmayan_json(self):
        with self.assertRaises(tanima_api.TanimaHatasi):
            tanima_api.cevabi_ayristir('{"ad": "soğan"}')

    def test_bos_cevap(self):
        with self.assertRaises(tanima_api.TanimaHatasi):
            tanima_api.cevabi_ayristir('')

    def test_hatali_satirlar_atlanir(self):
        metin = '[{"ad": "", "miktar": 1, "birim": "adet"}, {"ad": "elma", "miktar": -1, "birim": "adet"}, ' \
                '{"ad": "un", "miktar": 500, "birim": "kilo"}, {"ad": "domates", "miktar": 3, "birim": "adet"}]'
        self.assertEqual(tanima_api.cevabi_ayristir(metin), [{'ad': 'domates', 'miktar': 3.0, 'birim': 'adet'}])

    def test_hata_mesaji_turkce(self):
        self.assertEqual(str(tanima_api.TanimaHatasi()),
                         'Görüntü tanıma şu an kullanılamıyor, malzemeleri elle ekleyebilirsin.')


class TanimaApiTesti(TestCase):
    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': ''})
    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    def test_anahtar_yoksa_tanima_hatasi(self, sahte_yaz):
        with self.assertRaises(tanima_api.TanimaHatasi):
            tanima_api.malzemeleri_tani(b'...')
        self.assertIn('GEMINI_API_KEY', sahte_yaz.call_args.args[0])

    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'sahte-anahtar'})
    @mock.patch('dolap.moduller.tanima_api.genai.Client')
    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    def test_servis_hatasi_tanima_hatasina_donusur(self, sahte_yaz, sahte_istemci):
        sahte_istemci.return_value.models.generate_content.side_effect = ConnectionError('ağ yok')
        with self.assertRaises(tanima_api.TanimaHatasi):
            tanima_api.malzemeleri_tani(b'...')
        # Gerçek hata türü ve ayrıntısı terminale yazılmalı
        yazilan = sahte_yaz.call_args.args[0]
        self.assertIn('ConnectionError', yazilan)
        self.assertIn('ağ yok', yazilan)

    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'sahte-anahtar'})
    @mock.patch('dolap.moduller.tanima_api.genai.Client')
    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    def test_json_olmayan_cevap_tanima_hatasi(self, sahte_yaz, sahte_istemci):
        sahte_istemci.return_value.models.generate_content.return_value.text = 'Merhaba, fotoğrafta domates var.'
        with self.assertRaises(tanima_api.TanimaHatasi):
            tanima_api.malzemeleri_tani(b'...')
        self.assertIn('Merhaba, fotoğrafta domates var.', sahte_yaz.call_args.args[0])

    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'sahte-anahtar'})
    @mock.patch('dolap.moduller.tanima_api.genai.Client')
    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    def test_zaman_asimi_turkce_mesaj_ve_terminale_gercek_hata(self, sahte_yaz, sahte_istemci):
        class ReadTimeout(Exception):   # httpx2.ReadTimeout yerine aynı adlı sahte hata
            pass
        sahte_istemci.return_value.models.generate_content.side_effect = ReadTimeout('timed out')
        with self.assertRaises(tanima_api.TanimaHatasi) as yakalanan:
            tanima_api.malzemeleri_tani(b'...')
        self.assertIn('20 saniyede cevap vermedi', str(yakalanan.exception))
        yazilan = sahte_yaz.call_args.args[0]
        self.assertIn('ReadTimeout', yazilan)
        self.assertIn('timed out', yazilan)

    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'sahte-anahtar', 'GEMINI_MODEL': ''})   # .env'den bağımsız
    @mock.patch('dolap.moduller.tanima_api.genai.Client')
    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    def test_zaman_asimi_tekrar_deneme_ve_dusunme_ayarlari(self, sahte_yaz, sahte_istemci):
        sahte_istemci.return_value.models.generate_content.return_value.text = '[]'
        tanima_api.malzemeleri_tani(b'...')
        ayarlar = sahte_istemci.call_args.kwargs['http_options']
        self.assertEqual(ayarlar.timeout, 20000)                  # 20 saniye
        self.assertEqual(ayarlar.retry_options.attempts, 1)       # tekrar deneme yok
        config = sahte_istemci.return_value.models.generate_content.call_args.kwargs['config']
        self.assertEqual(config.thinking_config.thinking_level, tanima_api.types.ThinkingLevel.LOW)
        # Başarılı istekte süre terminale yazılır
        self.assertIn('saniye sürdü', sahte_yaz.call_args.args[0])

    def test_zaman_asimi_mi(self):
        class ConnectTimeout(Exception):
            pass
        self.assertTrue(tanima_api.zaman_asimi_mi(ConnectTimeout()))
        self.assertFalse(tanima_api.zaman_asimi_mi(ConnectionError()))

    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'sahte-anahtar', 'GEMINI_MODEL': ''})
    @mock.patch('dolap.moduller.tanima_api.genai.Client')
    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    def test_basarili_cevap_ve_varsayilan_model(self, sahte_yaz, sahte_istemci):
        sahte_istemci.return_value.models.generate_content.return_value.text = \
            '[{"ad": "domates", "miktar": 3, "birim": "adet"}]'
        sonuc = tanima_api.malzemeleri_tani(b'...')
        self.assertEqual(sonuc, [{'ad': 'domates', 'miktar': 3.0, 'birim': 'adet'}])
        cagri = sahte_istemci.return_value.models.generate_content.call_args
        self.assertEqual(cagri.kwargs['model'], tanima_api.VARSAYILAN_MODEL)
        self.assertEqual(cagri.kwargs['config'].response_mime_type, 'application/json')

    @mock.patch.dict(os.environ, {'GEMINI_MODEL': 'baska-model'})
    def test_model_adi_ortam_degiskeninden(self):
        self.assertEqual(tanima_api.model_adi(), 'baska-model')


SAHTE_TANIMA = [
    {'ad': 'soğan', 'miktar': 2.0, 'birim': 'adet'},
    {'ad': 'domates', 'miktar': 3.0, 'birim': 'adet'},
]


def _onay_verisi(satirlar):
    """Onay formunun POST verisini üretir (Django formset biçiminde)."""
    veri = {
        'form-TOTAL_FORMS': str(len(satirlar)),
        'form-INITIAL_FORMS': '0',
        'form-MIN_NUM_FORMS': '0',
        'form-MAX_NUM_FORMS': '1000',
    }
    for sira, satir in enumerate(satirlar):
        veri[f'form-{sira}-ad'] = satir[0]
        veri[f'form-{sira}-miktar'] = satir[1]
        veri[f'form-{sira}-birim'] = satir[2]
        if satir[3]:
            veri[f'form-{sira}-ekle'] = 'on'
    return veri


class FotografAkisTesti(TestCase):
    def _yukle(self):
        dosya = SimpleUploadedFile('tezgah.png', _sahte_fotograf(3000, 2000), content_type='image/png')
        return self.client.post(reverse('fotograftan_ekle'), {'fotograf': dosya})

    @mock.patch('dolap.moduller.tanima_api.malzemeleri_tani', return_value=SAHTE_TANIMA)
    def test_yukleme_sonrasi_stok_degismez(self, sahte_tani):
        yanit = self._yukle()
        self.assertEqual(yanit.status_code, 200)
        self.assertEqual(StokKalemi.objects.count(), 0)        # HİÇBİR şey kaydedilmedi
        self.assertContains(yanit, 'value="soğan"')            # düzenlenebilir tabloda
        self.assertContains(yanit, 'name="form-0-miktar" value="2"')   # 2.0 değil 2
        self.assertNotContains(yanit, 'value="2.0"')
        self.assertContains(yanit, 'Onayla ve stoğa ekle')
        self.assertContains(yanit, '<th>Ekle</th>')
        self.assertContains(yanit, 'id="id_form-0-ekle" checked')   # varsayılan işaretli
        self.assertContains(yanit, 'data:image/jpeg;base64,')  # önizleme
        # Gemini'ye giden fotoğraf küçültülmüş JPEG olmalı
        gonderilen = sahte_tani.call_args.args[0]
        self.assertEqual(gonderilen[:2], b'\xff\xd8')

    def test_onay_sonrasi_stok_artar(self):
        stok.stoga_ekle('soğan', 1, 'adet')
        veri = _onay_verisi([
            ('soğan', '2', 'adet', True),
            ('domates', '3', 'adet', True),
            ('lastik', '1', 'adet', False),     # "Ekle" işareti kaldırılmış: eklenmez
            ('makarna', '250', 'gram', True),   # kullanıcının elle eklediği satır
            ('', '', 'adet', True),             # boş satır: yok sayılır
        ])
        yanit = self.client.post(reverse('fotograf_onayla'), veri)
        self.assertRedirects(yanit, reverse('stok_sayfasi'))
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='soğan').miktar, 3)   # 1 + 2
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='domates').miktar, 3)
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='makarna').miktar, 250)
        self.assertFalse(StokKalemi.objects.filter(malzeme__ad='lastik').exists())

    def test_miktarsiz_satir_hata_verir_stok_degismez(self):
        veri = _onay_verisi([('soğan', '2', 'adet', True), ('domates', '', 'adet', True)])
        yanit = self.client.post(reverse('fotograf_onayla'), veri)
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Miktar gir.')
        self.assertEqual(StokKalemi.objects.count(), 0)

    def test_bir_satir_hataliysa_hicbiri_eklenmez(self):
        Malzeme.objects.create(ad='peynir', varsayilan_birim='gram')
        stok.stoga_ekle('peynir', 200, 'gram')
        veri = _onay_verisi([('soğan', '2', 'adet', True), ('peynir', '1', 'adet', True)])
        yanit = self.client.post(reverse('fotograf_onayla'), veri)
        self.assertContains(yanit, 'Hiçbir malzeme eklenmedi')
        self.assertFalse(StokKalemi.objects.filter(malzeme__ad='soğan').exists())
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='peynir').miktar, 200)

    @mock.patch('dolap.moduller.tanima_api.malzemeleri_tani', return_value=SAHTE_TANIMA)
    def test_bozuk_dosya_hata_mesaji(self, sahte_tani):
        dosya = SimpleUploadedFile('bozuk.jpg', b'resim degil', content_type='image/jpeg')
        yanit = self.client.post(reverse('fotograftan_ekle'), {'fotograf': dosya})
        self.assertContains(yanit, 'Fotoğraf okunamadı')
        sahte_tani.assert_not_called()


@mock.patch.dict(os.environ, {'GEMINI_API_KEY': ''})
class AnahtarYokTesti(TestCase):
    def test_sayfa_uyariyla_acilir(self):
        yanit = self.client.get(reverse('fotograftan_ekle'))
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Görüntü tanıma şu an kullanılamıyor')
        self.assertContains(yanit, reverse('stok_ekle'))

    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    def test_yukleme_cokmez_hata_mesaji_verir(self, sahte_yaz):
        dosya = SimpleUploadedFile('tezgah.png', _sahte_fotograf(500, 400), content_type='image/png')
        yanit = self.client.post(reverse('fotograftan_ekle'), {'fotograf': dosya})
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Görüntü tanıma şu an kullanılamıyor, malzemeleri elle ekleyebilirsin.')
        self.assertContains(yanit, reverse('stok_ekle'))
        self.assertEqual(StokKalemi.objects.count(), 0)

    def test_elle_ekleme_calisir(self):
        self.client.post(reverse('stok_ekle'), {'ad': 'soğan', 'miktar': '1', 'birim': 'adet'})
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='soğan').miktar, 1)


class TerminalYazTesti(TestCase):
    def test_terminale_yazar(self):
        with mock.patch('builtins.print') as sahte_print:
            tanima_api.terminal_yaz('deneme hatası')
        self.assertIn('deneme hatası', sahte_print.call_args.args[0])


class BeklemeYazisiTesti(TestCase):
    def test_yukleme_sayfasinda_bekleme_yazisi_var(self):
        yanit = self.client.get(reverse('fotograftan_ekle'))
        self.assertContains(yanit, 'Malzemeler tanınıyor...')
        self.assertContains(yanit, 'id="bekleme"')


# ---------- 503/504'te yedek model ----------
def _kodlu_hata(kod):
    """Gemini'nin 503/504 gibi hatalarını taklit eden sahte hata (HTTP kodu 'code' alanında)."""
    hata = Exception(f'{kod} UNAVAILABLE')
    hata.code = kod
    return hata


@mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'sahte-anahtar', 'GEMINI_MODEL': '', 'GEMINI_YEDEK_MODEL': ''})
@mock.patch('dolap.moduller.tanima_api.terminal_yaz')
@mock.patch('dolap.moduller.tanima_api.genai.Client')
class YedekModelTesti(TestCase):
    def _cagrilan_modeller(self, sahte_istemci):
        modeller = []
        for cagri in sahte_istemci.return_value.models.generate_content.call_args_list:
            modeller.append(cagri.kwargs['model'])
        return modeller

    def _terminal_yazilari(self, sahte_yaz):
        yazilar = []
        for cagri in sahte_yaz.call_args_list:
            yazilar.append(cagri.args[0])
        return '\n'.join(yazilar)

    def test_503_ve_504te_yedek_modelle_bir_kez_daha_dener(self, sahte_istemci, sahte_yaz):
        for kod in [503, 504]:
            with self.subTest(kod=kod):
                sahte_istemci.reset_mock()
                sahte_yaz.reset_mock()
                basarili_cevap = mock.Mock(text='[{"ad": "domates", "miktar": 3, "birim": "adet"}]')
                sahte_istemci.return_value.models.generate_content.side_effect = [_kodlu_hata(kod), basarili_cevap]

                sonuc = tanima_api.malzemeleri_tani(b'...')

                self.assertEqual(sonuc, [{'ad': 'domates', 'miktar': 3.0, 'birim': 'adet'}])
                self.assertEqual(self._cagrilan_modeller(sahte_istemci), ['gemini-3.8-flash', 'gemini-3.5-flash-lite'])
                yazilar = self._terminal_yazilari(sahte_yaz)
                self.assertIn(f'gemini-3.8-flash {kod} verdi', yazilar)
                self.assertIn('Cevap veren model: gemini-3.5-flash-lite', yazilar)

    def test_yedek_model_minimal_dusunme_kullanir(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.side_effect = [_kodlu_hata(503), mock.Mock(text='[]')]
        tanima_api.malzemeleri_tani(b'...')
        cagrilar = sahte_istemci.return_value.models.generate_content.call_args_list
        self.assertEqual(cagrilar[0].kwargs['config'].thinking_config.thinking_level, tanima_api.types.ThinkingLevel.LOW)
        self.assertEqual(cagrilar[1].kwargs['config'].thinking_config.thinking_level, tanima_api.types.ThinkingLevel.MINIMAL)

    def test_yedek_de_basarisizsa_tanima_hatasi_ve_ucuncu_deneme_yok(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.side_effect = [_kodlu_hata(503), _kodlu_hata(503)]
        with self.assertRaises(tanima_api.TanimaHatasi):
            tanima_api.malzemeleri_tani(b'...')
        self.assertEqual(len(self._cagrilan_modeller(sahte_istemci)), 2)

    def test_baska_hatalarda_yedege_gecilmez(self, sahte_istemci, sahte_yaz):
        for kod in [400, 429, 500]:
            with self.subTest(kod=kod):
                sahte_istemci.reset_mock()
                sahte_istemci.return_value.models.generate_content.side_effect = _kodlu_hata(kod)
                with self.assertRaises(tanima_api.TanimaHatasi):
                    tanima_api.malzemeleri_tani(b'...')
                self.assertEqual(self._cagrilan_modeller(sahte_istemci), ['gemini-3.8-flash'])

    def test_istemci_zaman_asiminda_yedege_gecilmez(self, sahte_istemci, sahte_yaz):
        class ReadTimeout(Exception):
            pass
        sahte_istemci.return_value.models.generate_content.side_effect = ReadTimeout('timed out')
        with self.assertRaises(tanima_api.TanimaHatasi) as yakalanan:
            tanima_api.malzemeleri_tani(b'...')
        self.assertIn('20 saniyede cevap vermedi', str(yakalanan.exception))
        self.assertEqual(len(self._cagrilan_modeller(sahte_istemci)), 1)

    def test_yedek_model_ortam_degiskeninden_degisir(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.side_effect = [_kodlu_hata(503), mock.Mock(text='[]')]
        with mock.patch.dict(os.environ, {'GEMINI_YEDEK_MODEL': 'gemini-3.1-flash-lite'}):
            tanima_api.malzemeleri_tani(b'...')
        self.assertEqual(self._cagrilan_modeller(sahte_istemci)[1], 'gemini-3.1-flash-lite')

    def test_yedek_ana_modelle_ayniysa_tekrar_denenmez(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.side_effect = _kodlu_hata(503)
        with mock.patch.dict(os.environ, {'GEMINI_YEDEK_MODEL': 'gemini-3.8-flash'}):
            with self.assertRaises(tanima_api.TanimaHatasi):
                tanima_api.malzemeleri_tani(b'...')
        self.assertEqual(len(self._cagrilan_modeller(sahte_istemci)), 1)


# ---------- Prompt'a bilinen malzeme adları ----------
class BilinenAdlarTesti(TestCase):
    def test_prompt_bilinen_adlari_icerir(self):
        prompt = tanima_api.prompt_olustur(['biber', 'domates'])
        self.assertIn('biber, domates', prompt)
        self.assertIn('"yeşil biber" yerine "biber"', prompt)

    def test_liste_bossa_temel_prompt(self):
        self.assertEqual(tanima_api.prompt_olustur([]), tanima_api.PROMPT)
        self.assertEqual(tanima_api.prompt_olustur(None), tanima_api.PROMPT)

    def test_malzeme_adlari_alfabetik(self):
        Malzeme.objects.create(ad='yumurta')
        Malzeme.objects.create(ad='biber')
        self.assertEqual(stok.malzeme_adlari(), ['biber', 'yumurta'])

    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'sahte-anahtar'})
    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    @mock.patch('dolap.moduller.tanima_api.genai.Client')
    def test_gemini_istegine_adlar_gider(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.return_value.text = '[]'
        tanima_api.malzemeleri_tani(b'...', ['biber', 'soğan'])
        icerik = sahte_istemci.return_value.models.generate_content.call_args.kwargs['contents']
        self.assertIn('biber, soğan', icerik[1])

    @mock.patch('dolap.moduller.tanima_api.malzemeleri_tani', return_value=[])
    def test_sayfa_veritabanindaki_adlari_gonderir(self, sahte_tani):
        Malzeme.objects.create(ad='biber')
        Malzeme.objects.create(ad='domates')
        dosya = SimpleUploadedFile('tezgah.png', _sahte_fotograf(100, 100), content_type='image/png')
        self.client.post(reverse('fotograftan_ekle'), {'fotograf': dosya})
        self.assertEqual(sahte_tani.call_args.args[1], ['biber', 'domates'])

    @mock.patch('dolap.moduller.tanima_api.malzemeleri_tani',
                return_value=[{'ad': 'peynir', 'miktar': 150.5, 'birim': 'gram'}])
    def test_ondalikli_miktar_korunur(self, sahte_tani):
        dosya = SimpleUploadedFile('tezgah.png', _sahte_fotograf(100, 100), content_type='image/png')
        yanit = self.client.post(reverse('fotograftan_ekle'), {'fotograf': dosya})
        self.assertContains(yanit, 'name="form-0-miktar" value="150.5"')


# ---------- Telefondan kullanım ----------
def _telefon_fotografi():
    """iPhone/Android boyutunda (4032x3024) gürültülü JPEG üretir; gürültü iyi sıkışmadığı için dosya birkaç MB olur."""
    uretec = np.random.default_rng(0)
    resim = uretec.integers(0, 256, size=(3024, 4032, 3), dtype=np.uint8)
    basarili, kodlanmis = cv2.imencode('.jpg', resim, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return kodlanmis.tobytes()


SAHTE_HEIC = b'\x00\x00\x00\x18ftypheic' + b'\x00' * 200   # HEIC dosyasının baş baytları


class TelefonFotografTesti(TestCase):
    def test_heic_mi(self):
        self.assertTrue(goruntu_isleme.heic_mi(SAHTE_HEIC))
        self.assertTrue(goruntu_isleme.heic_mi(b'\x00\x00\x00\x18ftypmif1' + b'\x00' * 20))
        self.assertFalse(goruntu_isleme.heic_mi(_sahte_fotograf(10, 10)))
        self.assertFalse(goruntu_isleme.heic_mi(b'kisa'))

    def test_heic_turkce_uyari_verir(self):
        with self.assertRaises(ValueError) as hata:
            goruntu_isleme.fotografi_hazirla(SAHTE_HEIC)
        self.assertIn('HEIC', str(hata.exception))
        self.assertIn('En Uyumlu', str(hata.exception))

    def test_cok_buyuk_dosya_reddedilir(self):
        cok_buyuk = b'\xff\xd8' + b'\x00' * (21 * 1024 * 1024)
        with self.assertRaises(ValueError) as hata:
            goruntu_isleme.fotografi_hazirla(cok_buyuk)
        self.assertIn('çok büyük', str(hata.exception))

    def test_telefon_fotografi_1024e_iner(self):
        jpeg = goruntu_isleme.fotografi_hazirla(_telefon_fotografi())
        resim = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual((resim.shape[1], resim.shape[0]), (1024, 768))

    @mock.patch('dolap.moduller.tanima_api.malzemeleri_tani', return_value=SAHTE_TANIMA)
    def test_buyuk_telefon_fotografi_sayfadan_islenir(self, sahte_tani):
        baytlar = _telefon_fotografi()
        self.assertGreater(len(baytlar), 3 * 1024 * 1024)   # gerçekten büyük (Django geçici dosyaya yazar)
        dosya = SimpleUploadedFile('IMG_0001.jpg', baytlar, content_type='image/jpeg')
        yanit = self.client.post(reverse('fotograftan_ekle'), {'fotograf': dosya})
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Onayla ve stoğa ekle')
        self.assertLess(len(sahte_tani.call_args.args[0]), 1024 * 1024)   # Gemini'ye küçük JPEG gider

    @mock.patch('dolap.moduller.tanima_api.malzemeleri_tani', return_value=SAHTE_TANIMA)
    def test_heic_sayfada_cokmez_uyari_gosterir(self, sahte_tani):
        dosya = SimpleUploadedFile('IMG_0001.HEIC', SAHTE_HEIC, content_type='image/heic')
        yanit = self.client.post(reverse('fotograftan_ekle'), {'fotograf': dosya})
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'HEIC formatında')
        sahte_tani.assert_not_called()

    def test_yukleme_alani_kamerayi_acar(self):
        yanit = self.client.get(reverse('fotograftan_ekle'))
        self.assertContains(yanit, 'accept="image/*"')
        self.assertContains(yanit, 'capture="environment"')


class TelefonErisimTesti(TestCase):
    def test_yerel_ag_ip_adresiyle_acilir(self):
        yanit = self.client.get(reverse('stok_sayfasi'), HTTP_HOST='192.168.1.35:8000')
        self.assertEqual(yanit.status_code, 200)

    def test_tablolar_telefon_etiketli(self):
        stok.stoga_ekle('soğan', 2, 'adet')
        yanit = self.client.get(reverse('stok_sayfasi'))
        self.assertContains(yanit, 'class="duyarli"')
        self.assertContains(yanit, 'data-etiket="Miktar"')

    def test_telefon_adresi_komutu(self):
        cikti = StringIO()
        with mock.patch('dolap.management.commands.telefon_adresi.yerel_ip_bul', return_value='192.168.1.35'):
            call_command('telefon_adresi', stdout=cikti)
        self.assertIn('Telefondan aç: http://192.168.1.35:8000', cikti.getvalue())

    def test_telefon_adresi_komutu_ag_yoksa_cokmez(self):
        cikti = StringIO()
        with mock.patch('dolap.management.commands.telefon_adresi.yerel_ip_bul', return_value=None):
            call_command('telefon_adresi', stdout=cikti)
        self.assertIn('bulunamadı', cikti.getvalue())
