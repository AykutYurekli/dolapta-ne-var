# Tüm testler. Çalıştırmak için: python manage.py test
# Bölümler: birimler/stok (Faz 1), kalori (Faz 2), tarif eşleştirme (Faz 3), yemeği yaptım (Faz 4),
# fotoğraftan ekleme (Faz 5). Gemini testleri gerçek API'yi ÇAĞIRMAZ; istemci unittest.mock ile taklit edilir.
import base64
import json
import os
import tempfile
import urllib.error
import urllib.parse
from datetime import date, datetime, timedelta, timezone as saat_dilimi
from io import StringIO
from pathlib import Path
from unittest import mock

import cv2
import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (KATEGORI_SECENEKLERI, AlisverisKalemi, Malzeme, StokKalemi, Tarif, TarifMalzemesi, YemekGecmisi,
                     ad_gorunumu)
from .moduller import (birimler, emoji, goruntu_isleme, gorsel, kalori, ozet, stok, tanima_api, tarif_arama,
                       tarif_eslestirme, vikipedi,
                       malzeme_listesi, qr, alisveris, alisveris_listesi, gecmis, grafikler, istatistik, tarif_onerisi, porsiyon)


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
    fixtures = ['malzemeler']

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
    fixtures = ['malzemeler']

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
    fixtures = ['malzemeler']

    def test_stok_sayfasinda_kcal_ve_toplam(self):
        stok.stoga_ekle('yumurta', 2, 'adet')
        yanit = self.client.get(reverse('stok_sayfasi'))
        self.assertContains(yanit, 'Tahmini kcal')
        self.assertContains(yanit, '143 kcal')
        self.assertContains(yanit, 'Toplam tahmini kalori')

    def test_veri_yok_yazar(self):
        Malzeme.objects.create(ad='gizem')
        stok.stoga_ekle('gizem', 1, 'adet')
        self.assertContains(self.client.get(reverse('stok_sayfasi')), 'veri yok')

    def test_duzenleme_malzeme_bilgisini_degistirir(self):
        kalem = stok.stoga_ekle('yumurta', 2, 'adet')
        self.client.post(reverse('stok_duzenle', args=[kalem.pk]),
                         {'ad': 'Yumurta', 'miktar': '3', 'birim': 'adet', 'adet_gram': '60', 'kalori_100g': '150'})
        kalem.refresh_from_db()
        self.assertEqual(kalem.miktar, 3)
        self.assertEqual(kalem.malzeme.adet_gram, 60)
        self.assertEqual(kalem.malzeme.kalori_100g, 150)


class AdGorunumuTesti(TestCase):
    fixtures = ['malzemeler']

    def test_bas_harf_buyur(self):
        self.assertEqual(ad_gorunumu('domates'), 'Domates')
        self.assertEqual(ad_gorunumu('ışık'), 'Işık')
        self.assertEqual(ad_gorunumu('incir'), 'İncir')

    def test_liste_buyuk_harfli_gosterir_veritabani_kucuk_kalir(self):
        stok.stoga_ekle('domates', 1, 'adet')
        self.assertContains(self.client.get(reverse('stok_sayfasi')), 'Domates')
        self.assertEqual(StokKalemi.objects.get().malzeme.ad, 'domates')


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
    fixtures = ['malzemeler', 'demo']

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
        self.assertContains(yanit, '2 adet eksik')
        self.assertContains(yanit, ' var</span>')
        self.assertContains(yanit, 'Yapılışı')


class GramajBilinmiyorTesti(TestCase):
    """Adetli malzemenin gramı bilinmiyorsa sayfa çökmemeli, sadece o tarif uyarı göstermeli."""
    fixtures = ['malzemeler', 'demo']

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
    fixtures = ['malzemeler', 'demo']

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
    fixtures = ['malzemeler']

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
    fixtures = ['malzemeler']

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
    fixtures = ['malzemeler']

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


# ---------- Tasarım: emoji, ana sayfa özeti, menü ----------
class EmojiTesti(TestCase):
    def test_bilinen_malzemeler(self):
        self.assertEqual(emoji.malzeme_emojisi('domates'), '🍅')
        self.assertEqual(emoji.malzeme_emojisi('yumurta'), '🥚')
        self.assertEqual(emoji.malzeme_emojisi('soğan'), '🧅')
        self.assertEqual(emoji.malzeme_emojisi('peynir'), '🧀')

    def test_buyuk_harf_ve_bosluk_fark_etmez(self):
        self.assertEqual(emoji.malzeme_emojisi('  Domates '), '🍅')
        self.assertEqual(emoji.malzeme_emojisi('IŞIK'), '🥫')   # Türkçe I -> ı, listede yok

    def test_ad_icindeki_kelimeden_bulur(self):
        self.assertEqual(emoji.malzeme_emojisi('beyaz peynir'), '🧀')

    def test_bilinmeyen_malzeme_konserve(self):
        self.assertEqual(emoji.malzeme_emojisi('lastik'), '🥫')

    def test_tarif_emojisi(self):
        self.assertEqual(emoji.tarif_emojisi('Peynirli Makarna'), '🍝')
        self.assertEqual(emoji.tarif_emojisi('Çoban Salata'), '🥗')
        self.assertEqual(emoji.tarif_emojisi('Bilinmeyen Yemek'), '🍽️')


class AnaSayfaOzetiTesti(TestCase):
    def setUp(self):
        # 4 tarif: eksiği 0, 1, 2 ve 3 malzeme olan
        adlar = ['a', 'b', 'c', 'd']
        for ad in adlar:
            Malzeme.objects.create(ad=ad, varsayilan_birim='gram', kalori_100g=100)
        stok.stoga_ekle('a', 100, 'gram')
        for tarif_adi, malzemeler in [('Sıfır', ['a']), ('Bir', ['a', 'b']),
                                      ('İki', ['a', 'b', 'c']), ('Üç', ['b', 'c', 'd'])]:
            tarif = Tarif.objects.create(ad=tarif_adi, yapilis='-')
            for ad in malzemeler:
                TarifMalzemesi.objects.create(tarif=tarif, malzeme=Malzeme.objects.get(ad=ad),
                                              miktar=50, birim='gram')

    def test_sayilar(self):
        sonuc = ozet.ana_sayfa_ozeti()
        self.assertEqual(sonuc['malzeme_sayisi'], 1)
        self.assertEqual(sonuc['toplam_kcal'], 100)
        self.assertEqual(sonuc['yapilabilen_sayisi'], 1)
        self.assertEqual(sonuc['az_eksikli_sayisi'], 2)   # "Bir" ve "İki"; "Üç" sayılmaz

    def test_ilk_tarifler_en_fazla_uc(self):
        for i in range(5):
            tarif = Tarif.objects.create(ad=f'Kolay {i}', yapilis='-')
            TarifMalzemesi.objects.create(tarif=tarif, malzeme=Malzeme.objects.get(ad='a'),
                                          miktar=10, birim='gram')
        sonuc = ozet.ana_sayfa_ozeti()
        self.assertEqual(sonuc['yapilabilen_sayisi'], 6)
        self.assertEqual(len(sonuc['ilk_tarifler']), 3)
        self.assertEqual(sonuc['ilk_tarifler'][0]['emoji'], '🍲')   # adda kelime yok: Ana yemek emojisi

    def test_stok_bosken_cokmez(self):
        StokKalemi.objects.all().delete()
        sonuc = ozet.ana_sayfa_ozeti()
        self.assertEqual(sonuc['malzeme_sayisi'], 0)
        self.assertEqual(sonuc['yapilabilen_sayisi'], 0)
        self.assertEqual(sonuc['ilk_tarifler'], [])


class AnaSayfaTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_karsilama_ve_kartlar(self):
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertContains(yanit, 'Dolabındakini söyle, ne pişireceğini biz bulalım.')
        self.assertContains(yanit, 'Fotoğrafla Ekle</a>')
        self.assertContains(yanit, 'karsilama.svg')   # emoji süsü yerine illüstrasyon
        self.assertContains(yanit, reverse('tarifler_sayfasi') + '#simdi')
        self.assertContains(yanit, reverse('tarifler_sayfasi') + '#alisveris')
        self.assertContains(yanit, 'Menemen')                         # demo stokla yapılabilir
        self.assertEqual(yanit.context['ozet']['malzeme_sayisi'], StokKalemi.objects.count())

    def test_stok_bosken_bos_durum_mesaji(self):
        StokKalemi.objects.all().delete()
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertContains(yanit, 'şu an tam yapılabilen bir tarif yok')

    def test_stokta_malzeme_resmi_ya_da_ikon_gorunur(self):
        yanit = self.client.get(reverse('stok_sayfasi'))
        self.assertNotContains(yanit, '🍅')
        self.assertContains(yanit, 'class="malzeme-resmi')

    def assertAktifMenu(self, yanit, yazi):
        """Vurgulanan menü bağlantısının yazısının beklenen olduğunu denetler."""
        self.assertRegex(yanit.content.decode(), r'(?s)class="aktif">(?:(?!</a>).)*' + yazi + '</a>')

    def test_aktif_menu(self):
        aktif = 'class="aktif">'
        # Bağlantının içinde ikon da var: "aktif" ile yazı arasında başka etiketler olabilir
        self.assertAktifMenu(self.client.get(reverse('ana_sayfa')), 'Ana sayfa')
        self.assertAktifMenu(self.client.get(reverse('stok_ekle')), 'Dolabım')
        self.assertAktifMenu(self.client.get(reverse('tarifler_sayfasi')), 'Tarifler')
        self.assertAktifMenu(self.client.get(reverse('fotograftan_ekle')), 'Fotoğrafla Ekle')
        # Her sayfada yalnızca bir menü bağlantısı vurgulanır
        self.assertContains(self.client.get(reverse('stok_sayfasi')), aktif, count=1)

    def test_yazi_tipi_internetsiz(self):
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertNotContains(yanit, 'fonts.googleapis.com')


# ---------- Vikipedi'den tarif fotoğrafı (gerçek istek ATILMAZ, _istek_at taklit edilir) ----------
SAHTE_SAYFALAR = {
    # (site, başlık): Vikipedi'nin döndüreceği sayfa
    ('tr', 'Menemen (yemek)'): {'title': 'Menemen (yemek)', 'pageimage': 'Menemen.jpg',
                        'original': {'source': 'https://upload.wikimedia.org/menemen.jpg'}},
    ('en', 'Omelette'): {'title': 'Omelette', 'pageimage': 'Omelet.png',
                         'original': {'source': 'https://upload.wikimedia.org/omelet.png'}},
    ('tr', 'Omlet'): {'title': 'Omlet'},   # sayfa var ama fotoğrafı yok -> İngilizceye geçilir
}

SAHTE_LISANS = {'query': {'pages': [{'imageinfo': [{
    'descriptionurl': 'https://commons.wikimedia.org/wiki/File:Menemen.jpg',
    'extmetadata': {
        'LicenseShortName': {'value': 'CC BY-SA 4.0'},
        'Artist': {'value': '<a href="//commons.wikimedia.org/wiki/User:Ali">Ali Veli</a>'},
    },
}]}]}}


def _sahte_istek(adres):
    """Gerçek internete çıkmadan Vikipedi cevaplarını taklit eder."""
    if 'upload.wikimedia.org' in adres:
        return _sahte_fotograf(1600, 1200)            # indirilen fotoğraf (PNG)
    parca = urllib.parse.urlparse(adres)
    site = parca.netloc.split('.')[0]                 # 'tr' veya 'en'
    parametreler = urllib.parse.parse_qs(parca.query)
    basliklar = parametreler['titles'][0].split('|')
    if basliklar[0].startswith('File:'):
        return json.dumps(SAHTE_LISANS).encode()      # lisans sorgusu
    sayfalar = []
    for baslik in basliklar:
        sayfa = SAHTE_SAYFALAR.get((site, baslik))
        if sayfa is None:
            sayfa = {'title': baslik, 'missing': True}   # böyle bir sayfa yok
        sayfalar.append(sayfa)
    return json.dumps({'query': {'pages': sayfalar}}).encode()


class VikipediModulTesti(TestCase):
    def test_dosya_adi_turkce_harfsiz(self):
        self.assertEqual(vikipedi.dosya_adi_yap('Çoban Salata'), 'coban-salata.jpg')
        self.assertEqual(vikipedi.dosya_adi_yap('Fırın Patates'), 'firin-patates.jpg')
        self.assertEqual(vikipedi.dosya_adi_yap('İçli Köfte!'), 'icli-kofte.jpg')

    def test_api_adresi_istenen_parametreler(self):
        adres = vikipedi.api_adresi('tr', {'action': 'query', 'prop': 'pageimages', 'piprop': 'original'})
        self.assertTrue(adres.startswith('https://tr.wikipedia.org/w/api.php?'))
        self.assertIn('action=query', adres)
        self.assertIn('prop=pageimages', adres)
        self.assertIn('piprop=original', adres)

    def test_sayfa_cevabi_ayristirma(self):
        cevap = {'query': {'pages': [SAHTE_SAYFALAR[('tr', 'Menemen (yemek)')]]}}
        self.assertEqual(vikipedi.sayfa_cevabini_ayristir(cevap), {
            'sayfa': 'Menemen (yemek)', 'dosya': 'Menemen.jpg', 'adres': 'https://upload.wikimedia.org/menemen.jpg'})
        self.assertIsNone(vikipedi.sayfa_cevabini_ayristir({'batchcomplete': True}))
        self.assertIsNone(vikipedi.sayfa_cevabini_ayristir({'query': {'pages': [{'title': 'Omlet'}]}}))
        # Birden fazla yazım sorulduğunda fotoğrafı olan sayfa seçilir
        iki_sayfa = {'query': {'pages': [{'title': 'Sade Pilav', 'missing': True}, SAHTE_SAYFALAR[('tr', 'Menemen (yemek)')]]}}
        self.assertEqual(vikipedi.sayfa_cevabini_ayristir(iki_sayfa)['sayfa'], 'Menemen (yemek)')

    def test_baslik_yazimlari(self):
        self.assertEqual(vikipedi.baslik_yazimlari('Peynirli Makarna'), ['Peynirli Makarna', 'Peynirli makarna'])
        self.assertEqual(vikipedi.baslik_yazimlari('Fırın Patates'), ['Fırın Patates', 'Fırın patates'])
        self.assertEqual(vikipedi.baslik_yazimlari('Menemen'), ['Menemen'])

    def test_lisans_ayristirma_html_temizlenir(self):
        sonuc = vikipedi.lisans_cevabini_ayristir(SAHTE_LISANS)
        self.assertEqual(sonuc['lisans'], 'CC BY-SA 4.0')
        self.assertEqual(sonuc['yazar'], 'Ali Veli')
        self.assertEqual(sonuc['dosya_sayfasi'], 'https://commons.wikimedia.org/wiki/File:Menemen.jpg')

    def test_lisans_yoksa_bilinmiyor(self):
        self.assertEqual(vikipedi.lisans_cevabini_ayristir({})['lisans'], 'bilinmiyor')

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_turkcede_bulunur(self, sahte):
        bulunan = vikipedi.tarif_fotografini_bul('Menemen')
        self.assertEqual(bulunan['site'], 'tr')
        self.assertEqual(bulunan['lisans'], 'CC BY-SA 4.0')
        resim = cv2.imdecode(np.frombuffer(bulunan['jpeg'], dtype=np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual((resim.shape[1], resim.shape[0]), (800, 600))   # 1600x1200 -> 800 genişlik
        self.assertEqual(bulunan['jpeg'][:2], b'\xff\xd8')               # JPEG

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_farkli_turkce_baslik_kullanilir(self, sahte):
        # "Menemen" başlığı ilçedir; yemeğin sayfası "Menemen (yemek)" diye aranmalı
        vikipedi.tarif_fotografini_bul('Menemen')
        ilk_adres = urllib.parse.unquote_plus(sahte.call_args_list[0].args[0])
        self.assertIn('titles=Menemen (yemek)', ilk_adres)

    def test_iletisim_yoksa_daha_yavas(self):
        with mock.patch.dict(os.environ, {'WIKI_ILETISIM': ''}):
            self.assertGreaterEqual(vikipedi.istek_araligi(), 6)   # dakikada en fazla 10 istek
        with mock.patch.dict(os.environ, {'WIKI_ILETISIM': 'https://github.com/ornek'}):
            self.assertEqual(vikipedi.istek_araligi(), vikipedi.BEKLEME_SANIYE)

    @mock.patch('dolap.moduller.vikipedi.time.sleep')
    @mock.patch('dolap.moduller.vikipedi.urllib.request.urlopen')
    def test_uzun_retry_after_erken_denemez(self, sahte_urlopen, sahte_bekle):
        sahte_urlopen.side_effect = urllib.error.HTTPError('adres', 429, 'x', {'Retry-After': '600'}, None)
        with self.assertRaises(vikipedi.BaglantiHatasi):
            vikipedi._istek_at('https://tr.wikipedia.org/w/api.php')
        self.assertEqual(sahte_urlopen.call_count, 1)

    def test_user_agent_iletisim_bilgisi(self):
        with mock.patch.dict(os.environ, {'WIKI_ILETISIM': ''}):
            self.assertEqual(vikipedi.kullanici_ajani(), vikipedi.KULLANICI_AJANI)
        with mock.patch.dict(os.environ, {'WIKI_ILETISIM': 'https://github.com/ornek'}):
            self.assertIn('https://github.com/ornek)', vikipedi.kullanici_ajani())

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_turkcede_yoksa_ingilizce_adla_aranir(self, sahte):
        bulunan = vikipedi.tarif_fotografini_bul('Omlet')
        self.assertEqual(bulunan['site'], 'en')
        self.assertEqual(bulunan['sayfa'], 'Omelette')
        adresler = [cagri.args[0] for cagri in sahte.call_args_list]
        self.assertIn('en.wikipedia.org', adresler[1])
        self.assertIn('titles=Omelette', adresler[1])

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_hicbir_yerde_yoksa_none(self, sahte):
        self.assertIsNone(vikipedi.tarif_fotografini_bul('Bilinmeyen Yemek'))
        self.assertEqual(sahte.call_count, 1)   # İngilizce adı yok: sadece Türkçe aranır

    def test_kucuk_fotograf_buyutulmez(self):
        jpeg = goruntu_isleme.genislige_kucult(_sahte_fotograf(500, 300))
        resim = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual((resim.shape[1], resim.shape[0]), (500, 300))

    @mock.patch('dolap.moduller.vikipedi.time.sleep')
    @mock.patch('dolap.moduller.vikipedi.urllib.request.urlopen')
    def test_istek_user_agent_ve_bekleme(self, sahte_urlopen, sahte_bekle):
        sahte_urlopen.return_value.__enter__.return_value.read.return_value = b'{}'
        vikipedi._istek_at('https://tr.wikipedia.org/w/api.php')
        istek = sahte_urlopen.call_args.args[0]
        self.assertIn('DolaptaNeVar', istek.get_header('User-agent'))
        sahte_bekle.assert_called_once_with(vikipedi.istek_araligi())

    @mock.patch('dolap.moduller.vikipedi.time.sleep')
    @mock.patch('dolap.moduller.vikipedi.urllib.request.urlopen')
    def test_429_gelirse_bekleyip_bir_kez_daha_dener(self, sahte_urlopen, sahte_bekle):
        cok_istek = urllib.error.HTTPError('adres', 429, 'Too Many Requests', {'Retry-After': '7'}, None)
        basarili = mock.MagicMock()
        basarili.__enter__.return_value.read.return_value = b'{}'
        sahte_urlopen.side_effect = [cok_istek, basarili]
        self.assertEqual(vikipedi._istek_at('https://tr.wikipedia.org/w/api.php'), b'{}')
        self.assertIn(mock.call(7), sahte_bekle.call_args_list)   # Retry-After kadar beklendi

    @mock.patch('dolap.moduller.vikipedi.time.sleep')
    @mock.patch('dolap.moduller.vikipedi.urllib.request.urlopen')
    def test_ucuncu_429da_vazgecer(self, sahte_urlopen, sahte_bekle):
        sahte_urlopen.side_effect = urllib.error.HTTPError('adres', 429, 'Too Many Requests', {}, None)
        with self.assertRaises(vikipedi.BaglantiHatasi):
            vikipedi._istek_at('https://tr.wikipedia.org/w/api.php')
        self.assertEqual(sahte_urlopen.call_count, vikipedi.EN_FAZLA_DENEME)   # 3 denemeden sonra vazgeçer

    @mock.patch('dolap.moduller.vikipedi.time.sleep')
    @mock.patch('dolap.moduller.vikipedi.urllib.request.urlopen',
                side_effect=urllib.error.URLError('ag yok'))
    def test_internet_yoksa_turkce_hata(self, sahte_urlopen, sahte_bekle):
        with self.assertRaises(vikipedi.BaglantiHatasi) as hata:
            vikipedi._istek_at('https://tr.wikipedia.org/w/api.php')
        self.assertIn('İnternet bağlantını kontrol et', str(hata.exception))

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_uygun_fotograf_yok_listesi_internete_cikmaz(self, sahte):
        self.assertIsNone(vikipedi.tarif_fotografini_bul('Tavuk Sote'))
        sahte.assert_not_called()

    def test_kaynak_tablosu(self):
        menemen = Tarif(ad='Menemen', fotograf='dolap/tarifler/menemen.jpg', fotograf_yazar='Ali Veli',
                        fotograf_lisans='CC BY-SA 4.0',
                        fotograf_kaynak='https://commons.wikimedia.org/wiki/File:Menemen_%C3%A7anak.jpg')
        patates = Tarif(ad='Fırın Patates')
        metin = vikipedi.kaynak_tablosu([menemen, patates], '2026-12-16')
        self.assertIn('[Menemen_çanak.jpg](https://commons.wikimedia.org/wiki/File:Menemen_%C3%A7anak.jpg)', metin)
        self.assertIn('| Ali Veli | CC BY-SA 4.0 |', metin)
        self.assertIn('`menemen.jpg`', metin)
        self.assertIn('| Fırın Patates | — | Fotoğraf yok (emoji gösterilir)', metin)


class FotografIndirKomutuTesti(TestCase):
    def setUp(self):
        self.menemen = Tarif.objects.create(ad='Menemen', yapilis='-')
        self.omlet = Tarif.objects.create(ad='Omlet', yapilis='-')
        self.bilinmeyen = Tarif.objects.create(ad='Bilinmeyen Yemek', yapilis='-')
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.klasor = Path(gecici.name) / 'tarifler'
        self.kaynak = Path(gecici.name) / 'fotograf_kaynaklari.md'
        for ad, deger in [('HEDEF_KLASOR', self.klasor), ('KAYNAK_DOSYASI', self.kaynak)]:
            yama = mock.patch(f'dolap.management.commands.fotograf_indir.{ad}', deger)
            yama.start()
            self.addCleanup(yama.stop)

    def _yenile(self):
        for tarif in [self.menemen, self.omlet, self.bilinmeyen]:
            tarif.refresh_from_db()

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_fotograflar_ve_kaynak_bilgisi_kaydedilir(self, sahte):
        cikti = StringIO()
        call_command('fotograf_indir', stdout=cikti)
        self._yenile()
        self.assertEqual(self.menemen.fotograf, 'dolap/tarifler/menemen.jpg')
        self.assertEqual(self.menemen.fotograf_yazar, 'Ali Veli')
        self.assertEqual(self.menemen.fotograf_lisans, 'CC BY-SA 4.0')
        self.assertEqual(self.menemen.fotograf_kaynak, 'https://commons.wikimedia.org/wiki/File:Menemen.jpg')
        self.assertEqual(self.omlet.fotograf, 'dolap/tarifler/omlet.jpg')
        self.assertEqual(self.bilinmeyen.fotograf, '')
        self.assertTrue((self.klasor / 'menemen.jpg').exists())
        kaynak = self.kaynak.read_text(encoding='utf-8')
        self.assertIn('CC BY-SA 4.0', kaynak)
        self.assertIn('Bilinmeyen Yemek | — | Fotoğraf yok', kaynak)
        self.assertIn('Bitti: 2/3', cikti.getvalue())

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_varsayilan_sadece_fotografsizlari_isler(self, sahte):
        self.menemen.fotograf = 'dolap/tarifler/eski.jpg'
        self.menemen.save()
        cikti = StringIO()
        call_command('fotograf_indir', stdout=cikti)
        self.menemen.refresh_from_db()
        self.assertEqual(self.menemen.fotograf, 'dolap/tarifler/eski.jpg')   # dokunulmadı
        self.assertIn('2 tarif için', cikti.getvalue())
        self.assertNotIn('Menemen', cikti.getvalue())

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_tarif_secenegi_ve_hepsi(self, sahte):
        self.menemen.fotograf = 'dolap/tarifler/eski.jpg'
        self.menemen.save()
        call_command('fotograf_indir', '--tarif', 'Menemen', stdout=StringIO())
        self._yenile()
        self.assertEqual(self.menemen.fotograf, 'dolap/tarifler/menemen.jpg')   # yeniden indirildi
        self.assertEqual(self.omlet.fotograf, '')                               # seçilmedi
        call_command('fotograf_indir', '--hepsi', stdout=StringIO())
        self._yenile()
        self.assertEqual(self.omlet.fotograf, 'dolap/tarifler/omlet.jpg')

    def test_bilinmeyen_tarif_adi_hata(self):
        with self.assertRaises(CommandError):
            call_command('fotograf_indir', '--tarif', 'Yok Böyle Yemek', stdout=StringIO())

    @mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=_sahte_istek)
    def test_uygun_fotograf_yok_listesindeki_eski_fotograf_silinir(self, sahte):
        sote = Tarif.objects.create(ad='Tavuk Sote', yapilis='-', fotograf='dolap/tarifler/tavuk-sote.jpg',
                                    fotograf_yazar='X', fotograf_lisans='CC0')
        self.klasor.mkdir(parents=True)
        (self.klasor / 'tavuk-sote.jpg').write_bytes(b'yanlis fotograf')
        cikti = StringIO()
        call_command('fotograf_indir', '--tarif', 'Tavuk Sote', stdout=cikti)
        sote.refresh_from_db()
        self.assertEqual(sote.fotograf, '')
        self.assertEqual(sote.fotograf_yazar, '')
        self.assertFalse((self.klasor / 'tavuk-sote.jpg').exists())
        self.assertIn('[atla]', cikti.getvalue())

    @mock.patch('dolap.moduller.vikipedi._istek_at',
                side_effect=vikipedi.BaglantiHatasi('Vikipedi\'ye bağlanılamadı.'))
    def test_internet_yoksa_cokmez_ve_fotograflar_degismez(self, sahte):
        with self.assertRaises(CommandError) as hata:
            call_command('fotograf_indir', stdout=StringIO())
        self.assertIn('kalanlar için komutu tekrar çalıştır', str(hata.exception))
        self._yenile()
        self.assertEqual(self.menemen.fotograf, '')
        self.assertFalse(self.klasor.exists())

    def test_yarida_kesilirse_kaydedilenler_kalir(self):
        # Bilinmeyen Yemek (alfabetik ilk) tamam, Menemen'de internet kesiliyor
        def yarida_kesilen(adres):
            if 'titles=Menemen (yemek)' in urllib.parse.unquote_plus(adres):
                raise vikipedi.BaglantiHatasi('Vikipedi\'ye bağlanılamadı.')
            return _sahte_istek(adres)

        SAHTE_SAYFALAR[('tr', 'Bilinmeyen Yemek')] = SAHTE_SAYFALAR[('tr', 'Menemen (yemek)')]
        self.addCleanup(SAHTE_SAYFALAR.pop, ('tr', 'Bilinmeyen Yemek'))
        with mock.patch('dolap.moduller.vikipedi._istek_at', side_effect=yarida_kesilen):
            with self.assertRaises(CommandError) as hata:
                call_command('fotograf_indir', stdout=StringIO())
        self.assertIn('1 tarifin fotoğrafı kaydedildi', str(hata.exception))
        self._yenile()
        self.assertEqual(self.bilinmeyen.fotograf, 'dolap/tarifler/bilinmeyen-yemek.jpg')
        self.assertEqual(self.menemen.fotograf, '')
        self.assertIn('bilinmeyen-yemek.jpg', self.kaynak.read_text(encoding='utf-8'))


class TarifFotografiSayfaTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def setUp(self):
        self.menemen = Tarif.objects.get(ad='Menemen')
        self.menemen.fotograf = 'dolap/tarifler/menemen.jpg'
        self.menemen.fotograf_yazar = 'Ali Veli'
        self.menemen.fotograf_lisans = 'CC BY-SA 4.0'
        self.menemen.fotograf_kaynak = 'https://commons.wikimedia.org/wiki/File:Menemen.jpg'
        self.menemen.save()
        Tarif.objects.exclude(pk=self.menemen.pk).update(fotograf='')

    def test_fotograf_uc_sayfada_gorunur(self):
        for adres in [reverse('ana_sayfa'), reverse('tarifler_sayfasi'), reverse('tarif_detay', args=[self.menemen.pk])]:
            yanit = self.client.get(adres)
            self.assertContains(yanit, 'src="/static/dolap/tarifler/menemen.jpg"')

    def test_fotograf_altinda_yazar_ve_lisans(self):
        yanit = self.client.get(reverse('tarif_detay', args=[self.menemen.pk]))
        self.assertContains(yanit, 'Fotoğraf: Ali Veli, CC BY-SA 4.0')
        self.assertContains(yanit, 'href="https://commons.wikimedia.org/wiki/File:Menemen.jpg"')
        self.assertContains(yanit, '>Vikipedi</a>')

    def test_fotografsiz_tarifte_emoji_ve_kaynak_satiri_yok(self):
        makarna = Tarif.objects.get(ad='Peynirli Makarna')
        yanit = self.client.get(reverse('tarif_detay', args=[makarna.pk]))
        self.assertNotContains(yanit, '<img class="tarif-fotografi"')
        self.assertNotContains(yanit, 'class="fotograf-kaynagi"')
        self.assertContains(yanit, '🍝')
        self.assertContains(self.client.get(reverse('ana_sayfa')), 'class="tarif-emoji">🍝')


# ---------- Genişletilmiş demo verisi, kategori, arama ----------
class DemoVerisiTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_31_tarif_ve_her_kategoride_tarif_var(self):
        self.assertEqual(Tarif.objects.count(), 31)
        for kategori, yazi in KATEGORI_SECENEKLERI:
            self.assertTrue(Tarif.objects.filter(kategori=kategori).exists(), yazi)

    def test_her_malzemenin_kalorisi_ve_adet_grami_var(self):
        for malzeme in Malzeme.objects.all():
            self.assertGreater(malzeme.kalori_100g, 0, malzeme.ad)
            if malzeme.varsayilan_birim == 'adet':
                self.assertGreater(malzeme.adet_gram, 0, malzeme.ad)

    def test_hicbir_tarif_gramaj_hatasi_vermez(self):
        sonuclar = tarif_eslestirme.tarifleri_sirala(Tarif.objects.all(), stok.stok_sozlugu())
        for sonuc in sonuclar:
            self.assertEqual(sonuc['hata'], '', sonuc['tarif'].ad)

    def test_menemen_demo_stokla_en_ustte(self):
        yanit = self.client.get(reverse('tarifler_sayfasi'))
        self.assertEqual(yanit.context['yapilabilenler'][0]['tarif'].ad, 'Menemen')
        ana = self.client.get(reverse('ana_sayfa'))
        self.assertEqual(ana.context['ozet']['ilk_tarifler'][0]['tarif'].ad, 'Menemen')

    def test_fotografi_olan_tariflerin_dosyasi_ve_kaynagi_var(self):
        for tarif in Tarif.objects.exclude(fotograf=''):
            self.assertTrue((Path('dolap/static') / tarif.fotograf).exists(), tarif.ad)
            self.assertNotEqual(tarif.fotograf_lisans, '', tarif.ad)
            if tarif.fotograf_kaynak == '':
                self.assertEqual(tarif.fotograf_yazar, 'Elle eklendi', tarif.ad)   # elle eklenen fotoğraf
            else:
                self.assertTrue(tarif.fotograf_kaynak.startswith('https://'), tarif.ad)

    def test_yeni_emojiler(self):
        self.assertEqual(emoji.malzeme_emojisi('bal kabağı'), '🎃')    # "bal" 🍯 değil
        self.assertEqual(emoji.tarif_emojisi('Sigara Böreği'), '🥟')
        self.assertEqual(emoji.malzeme_emojisi('kırmızı mercimek'), '🫘')


class TarifAramaTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def _adlar(self, **parametreler):
        yanit = self.client.get(reverse('tarifler_sayfasi'), parametreler)
        kartlar = list(yanit.context['yapilabilenler']) + list(yanit.context['alisverisle'])
        return [kart['tarif'].ad for kart in kartlar]

    def test_ada_gore_arama_turkce_harf_duyarsiz(self):
        self.assertIn('İzmir Köfte', self._adlar(ara='izmir'))
        self.assertIn('Çılbır', self._adlar(ara='ÇILBIR'))
        self.assertEqual(self._adlar(ara='mercimek çorbası'), ['Mercimek Çorbası'])

    def test_malzemeye_gore_arama(self):
        adlar = self._adlar(ara='yumurta')
        self.assertIn('Menemen', adlar)
        self.assertIn('Çılbır', adlar)       # adında yok, malzemesinde var
        self.assertNotIn('Sütlaç', adlar)

    def test_kategori_filtresi(self):
        adlar = self._adlar(kategori='tatli')
        self.assertEqual(sorted(adlar), sorted(['Sütlaç', 'İrmik Helvası', 'Kabak Tatlısı']))

    def test_arama_ve_kategori_birlikte(self):
        self.assertEqual(self._adlar(ara='yoğurt', kategori='corba'), ['Yayla Çorbası'])

    def test_sonuc_yoksa_mesaj(self):
        yanit = self.client.get(reverse('tarifler_sayfasi'), {'ara': 'pizza'})
        self.assertContains(yanit, 'Aramana uyan tarif yok')
        self.assertContains(yanit, '0 tarif bulundu')

    def test_filtresiz_hepsi_ve_menemen_ustte(self):
        yanit = self.client.get(reverse('tarifler_sayfasi'))
        self.assertEqual(len(yanit.context['yapilabilenler']) + len(yanit.context['alisverisle']), 31)
        self.assertContains(yanit, 'name="ara"')
        self.assertContains(yanit, '<option value="corba"')

    def test_gecersiz_kategori_cokmez(self):
        yanit = self.client.get(reverse('tarifler_sayfasi'), {'kategori': 'yok-boyle'})
        self.assertEqual(yanit.status_code, 200)

    def test_kategori_etiketi_gorunur(self):
        yanit = self.client.get(reverse('tarifler_sayfasi'), {'kategori': 'corba'})
        self.assertContains(yanit, '<span class="etiket">Çorba</span>')

    def test_arama_modulu(self):
        tarifler = list(Tarif.objects.prefetch_related('malzemeler__malzeme'))
        self.assertEqual(len(tarif_arama.tarifleri_filtrele(tarifler)), 31)
        self.assertEqual([t.ad for t in tarif_arama.tarifleri_filtrele(tarifler, 'pırasa')], ['Zeytinyağlı Pırasa'])


# ---------- Malzeme listesi: serbest metin yok ----------
class MalzemeListesiTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_liste_dolu_ve_demo_malzemeleri_icinde(self):
        self.assertGreaterEqual(Malzeme.objects.count(), 150)
        for malzeme in Malzeme.objects.all():
            self.assertGreater(malzeme.kalori_100g, 0, malzeme.ad)
            if malzeme.varsayilan_birim == 'adet':
                self.assertGreater(malzeme.adet_gram, 0, malzeme.ad)

    def test_sadelestirilmis_adlar_cakismaz(self):
        adlar = [malzeme_listesi.sadelestir(x.ad) for x in Malzeme.objects.all()]
        self.assertEqual(len(adlar), len(set(adlar)))

    def test_turkce_karakter_ve_buyuk_harf_farki(self):
        for yazilan in ['sogan', 'SOĞAN', '  Soğan ']:
            self.assertEqual(malzeme_listesi.malzeme_bul(yazilan).ad, 'soğan')
        self.assertEqual(malzeme_listesi.malzeme_bul('INCIR').ad, 'incir')
        self.assertIsNone(malzeme_listesi.malzeme_bul('kapak'))

    def test_sogan_yazinca_stoktaki_sogana_eklenir(self):
        stok.stoga_ekle('sogan', 1, 'adet')
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='soğan').miktar, 3)

    def test_listede_olmayan_ad_kaydedilmez(self):
        sayi = Malzeme.objects.count()
        yanit = self.client.post(reverse('stok_ekle'), {'ad': 'kapak', 'miktar': '1', 'birim': 'adet'})
        self.assertContains(yanit, 'malzeme listesinde yok. Listeden bir malzeme seç.')
        self.assertEqual(Malzeme.objects.count(), sayi)
        with self.assertRaises(ValueError):
            stok.stoga_ekle('kapak', 1, 'adet')

    def test_formlarda_oneri_listesi(self):
        kalem = StokKalemi.objects.first()
        for adres in [reverse('stok_ekle'), reverse('stok_duzenle', args=[kalem.pk])]:
            yanit = self.client.get(adres)
            self.assertContains(yanit, 'list="malzeme-listesi"')
            self.assertContains(yanit, '<option value="Soğan">sogan</option>')

    def _duzenle(self, kalem, ad):
        return self.client.post(reverse('stok_duzenle', args=[kalem.pk]), {
            'ad': ad, 'miktar': '2', 'birim': 'adet', 'adet_gram': '999', 'kalori_100g': '999'})

    def test_duzenlemede_malzeme_degisince_yeni_malzemenin_bilgisi_korunur(self):
        kalem = StokKalemi.objects.get(malzeme__ad='soğan')
        self._duzenle(kalem, 'elma')
        kalem.refresh_from_db()
        self.assertEqual(kalem.malzeme.ad, 'elma')
        self.assertEqual(kalem.malzeme.adet_gram, 180)   # formdaki 999 yazılmadı

    def test_duzenlemede_zaten_stoktaki_ya_da_bilinmeyen_ad_reddedilir(self):
        kalem = StokKalemi.objects.get(malzeme__ad='soğan')
        self.assertContains(self._duzenle(kalem, 'domates'), 'zaten stokta')
        self.assertContains(self._duzenle(kalem, 'kapak'), 'malzeme listesinde yok')
        kalem.refresh_from_db()
        self.assertEqual(kalem.malzeme.ad, 'soğan')

    @mock.patch('dolap.moduller.tanima_api.malzemeleri_tani', return_value=[
        {'ad': 'domates', 'miktar': 1, 'birim': 'adet'}, {'ad': 'kapak', 'miktar': 1, 'birim': 'adet'}])
    def test_fotografta_listede_olmayan_satir_kirmizi(self, sahte_tani):
        dosya = SimpleUploadedFile('a.png', _sahte_fotograf(100, 100), content_type='image/png')
        yanit = self.client.post(reverse('fotograftan_ekle'), {'fotograf': dosya})
        self.assertContains(yanit, '<tr class="listede-yok">', count=1)
        self.assertEqual(len(sahte_tani.call_args.args[1]), Malzeme.objects.count())

    def test_onayda_listede_olmayan_ad_eklenmez(self):
        onceki = StokKalemi.objects.get(malzeme__ad='domates').miktar
        veri = _onay_verisi([('domates', '1', 'adet', True), ('kapak', '1', 'adet', True)])
        yanit = self.client.post(reverse('fotograf_onayla'), veri)
        self.assertContains(yanit, 'malzeme listesinde yok')
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='domates').miktar, onceki)
        veri = _onay_verisi([('domates', '1', 'adet', True), ('kapak', '1', 'adet', False)])
        self.client.post(reverse('fotograf_onayla'), veri)
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='domates').miktar, onceki + 1)

    def test_stok_tablosunda_tek_miktar_sutunu(self):
        yanit = self.client.get(reverse('stok_sayfasi'))
        self.assertContains(yanit, '2 adet')
        self.assertContains(yanit, '500 g')
        self.assertNotContains(yanit, '<th>Birim</th>')


class TelefonKartiTesti(TestCase):
    @mock.patch('dolap.moduller.qr.yerel_ip_bul', return_value='192.168.1.35')
    def test_kartta_adres_ve_svg_qr(self, sahte):
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertContains(yanit, 'Telefonunla aç')
        self.assertContains(yanit, 'http://192.168.1.35:8000')
        self.assertContains(yanit, '<svg')

    @mock.patch('dolap.moduller.qr.yerel_ip_bul', return_value=None)
    def test_ip_yoksa_kart_yok_sayfa_cokmez(self, sahte):
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertEqual(yanit.status_code, 200)
        self.assertNotContains(yanit, 'Telefonunla aç')
        self.assertIsNone(qr.telefon_karti())


class AkilliAlisverisTesti(TestCase):
    """Açgözlü alışveriş algoritması (moduller/alisveris.py)."""

    def setUp(self):
        # Her malzeme adet ile; 1 adet = 100 g (domates 120 g) ki gram karşılaştırması da denensin
        self.malzemeler = {}
        for ad in ['biber', 'domates', 'peynir', 'sogan', 'sucuk', 'un', 'yumurta', 'zeytin']:
            gram = 100
            if ad == 'domates':
                gram = 120
            self.malzemeler[ad] = Malzeme.objects.create(ad=ad, varsayilan_birim='adet', adet_gram=gram)

    def _tarif(self, ad, malzemeler):
        """malzemeler: [(malzeme adı, miktar, birim)] listesiyle tarif oluşturur."""
        tarif = Tarif.objects.create(ad=ad, yapilis='-')
        for malzeme_adi, miktar, birim in malzemeler:
            TarifMalzemesi.objects.create(tarif=tarif, malzeme=self.malzemeler[malzeme_adi],
                                          miktar=miktar, birim=birim)
        return tarif

    def _stok(self, *adlar):
        """Verilen her malzemeden 10 adet stoğa koyar ve stok sözlüğünü döndürür."""
        for ad in adlar:
            StokKalemi.objects.create(malzeme=self.malzemeler[ad], miktar=10, birim='adet')
        return stok.stok_sozlugu()

    def _oneri(self, stok_sozlugu, en_fazla=3):
        tarifler = Tarif.objects.order_by('ad')
        return alisveris.alisveris_onerisi(tarifler, stok_sozlugu, en_fazla)

    def _alinacak_adlar(self, sonuc):
        adlar = []
        for alinacak in sonuc['alinacaklar']:
            adlar.append(alinacak['malzeme'].ad)
        return adlar

    def _tarif_adlari(self, sonuc):
        adlar = []
        for tarif in sonuc['acilan_tarifler']:
            adlar.append(tarif.ad)
        return sorted(adlar)

    def test_bos_stok(self):
        self._tarif('Domates Dilimi', [('domates', 2, 'adet')])
        self._tarif('Yumurtalı Domates', [('domates', 1, 'adet'), ('yumurta', 2, 'adet')])
        self._tarif('Börek', [('un', 1, 'adet'), ('peynir', 1, 'adet'), ('yumurta', 1, 'adet'),
                              ('zeytin', 1, 'adet')])
        sonuc = self._oneri({})
        self.assertEqual(sonuc['durum'], 'oneri')
        # 1. tur: domates 1 tarif açar. 2. tur: yumurta 1 tarif daha açar.
        # 3. tur: Börek'in 4 eksiği var, açılmaz; o seçim sonunda atılır.
        self.assertEqual(self._alinacak_adlar(sonuc), ['domates', 'yumurta'])
        self.assertEqual(self._tarif_adlari(sonuc), ['Domates Dilimi', 'Yumurtalı Domates'])

    def test_her_seyi_olan_stok_gerek_yok(self):
        self._tarif('Menemen', [('domates', 2, 'adet'), ('yumurta', 2, 'adet'), ('biber', 1, 'adet')])
        sonuc = self._oneri(self._stok('domates', 'yumurta', 'biber'))
        self.assertEqual(sonuc['durum'], 'gerek_yok')
        self.assertEqual(sonuc['alinacaklar'], [])

    def test_tarif_yoksa_gerek_yok(self):
        self.assertEqual(self._oneri({})['durum'], 'gerek_yok')

    def test_bir_eksikli_tarifler(self):
        # Yumurta stokta; her tarifin tek eksiği var. Domates 2 tarifi birden açar, önce o seçilir.
        self._tarif('A', [('yumurta', 1, 'adet'), ('domates', 1, 'adet')])
        self._tarif('B', [('yumurta', 1, 'adet'), ('domates', 1, 'adet')])
        self._tarif('C', [('yumurta', 1, 'adet'), ('peynir', 1, 'adet')])
        self._tarif('D', [('yumurta', 1, 'adet'), ('sucuk', 1, 'adet')])
        self._tarif('E', [('yumurta', 1, 'adet'), ('zeytin', 1, 'adet')])
        sonuc = self._oneri(self._stok('yumurta'))
        # peynir, sucuk, zeytin 1'er tarif açar: eşitlikte alfabetik ilk ikisi alınır
        self.assertEqual(self._alinacak_adlar(sonuc), ['domates', 'peynir', 'sucuk'])
        self.assertEqual(self._tarif_adlari(sonuc), ['A', 'B', 'C', 'D'])

    def test_esitlikte_alfabetik_ilk_secilir(self):
        self._tarif('Zeytin Tabağı', [('zeytin', 5, 'adet')])
        self._tarif('Haşlanmış Yumurta', [('yumurta', 2, 'adet')])
        sonuc = self._oneri({}, en_fazla=1)
        self.assertEqual(self._alinacak_adlar(sonuc), ['yumurta'])
        self.assertEqual(self._tarif_adlari(sonuc), ['Haşlanmış Yumurta'])

    def test_tarif_acilmazsa_eksigi_en_cok_azaltan_secilir(self):
        # Hiçbir malzeme tek başına tarif açmıyor. biber 2 tarifte eksik, önce o seçilir;
        # sonra sogan ilk tarifi tamamlar.
        self._tarif('Biber Soğan', [('biber', 1, 'adet'), ('sogan', 1, 'adet')])
        self._tarif('Biber Unlu', [('biber', 1, 'adet'), ('un', 1, 'adet'), ('peynir', 1, 'adet')])
        sonuc = self._oneri({}, en_fazla=2)
        self.assertEqual(self._alinacak_adlar(sonuc), ['biber', 'sogan'])
        self.assertEqual(self._tarif_adlari(sonuc), ['Biber Soğan'])

    def test_hic_acilmiyorsa_durum_acilmiyor(self):
        self._tarif('Börek', [('un', 1, 'adet'), ('peynir', 1, 'adet'), ('yumurta', 1, 'adet'),
                              ('zeytin', 1, 'adet')])
        sonuc = self._oneri({})
        self.assertEqual(sonuc['durum'], 'acilmiyor')
        self.assertEqual(sonuc['alinacaklar'], [])

    def test_miktar_acilan_tariflerin_en_buyugu(self):
        # Stokta 1 yumurta var: tariflerden biri 2, diğeri 4 istiyor -> en çok 3 eksik
        StokKalemi.objects.create(malzeme=self.malzemeler['yumurta'], miktar=1, birim='adet')
        self._tarif('Omlet', [('yumurta', 2, 'adet')])
        self._tarif('Kek', [('yumurta', 4, 'adet')])
        sonuc = self._oneri(stok.stok_sozlugu())
        self.assertEqual(sonuc['alinacaklar'][0]['miktar'], 3)
        self.assertEqual(sonuc['alinacaklar'][0]['birim'], 'adet')

    def test_farkli_birimler_gram_uzerinden_karsilastirilir(self):
        # 2 adet domates = 240 g > 200 g, adetli olan seçilir
        self._tarif('Salata', [('domates', 200, 'gram')])
        self._tarif('Dolma', [('domates', 2, 'adet')])
        sonuc = self._oneri({})
        self.assertEqual(sonuc['alinacaklar'][0]['miktar'], 2)
        self.assertEqual(sonuc['alinacaklar'][0]['birim'], 'adet')

    def test_gramaji_bilinmeyen_tarif_atlanir(self):
        gizem = Malzeme.objects.create(ad='gizem', varsayilan_birim='adet', adet_gram=0)
        bozuk = Tarif.objects.create(ad='Bozuk', yapilis='-')
        TarifMalzemesi.objects.create(tarif=bozuk, malzeme=gizem, miktar=1, birim='adet')
        self._tarif('Omlet', [('yumurta', 2, 'adet')])
        sonuc = self._oneri({})
        self.assertEqual(self._tarif_adlari(sonuc), ['Omlet'])

    def test_ana_sayfada_oneri_gorunur(self):
        self._tarif('Omlet', [('yumurta', 2, 'adet')])
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertContains(yanit, 'Akıllı alışveriş')
        self.assertContains(yanit, '1 yeni tarif')
        self.assertContains(yanit, 'Yumurta')
        self.assertContains(yanit, '2 adet')

    def test_ana_sayfada_gerek_yok_mesaji(self):
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Şu an alışverişe gerek yok')

    def test_ana_sayfada_acilmiyor_mesaji(self):
        self._tarif('Börek', [('un', 1, 'adet'), ('peynir', 1, 'adet'), ('yumurta', 1, 'adet'),
                              ('zeytin', 1, 'adet')])
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertContains(yanit, '3 malzeme alsan bile')


class AkilliAlisverisDemoTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_demo_verisinde_oneri_cikar(self):
        sonuc = alisveris.ana_sayfa_alisverisi()
        self.assertEqual(sonuc['durum'], 'oneri')
        self.assertTrue(1 <= len(sonuc['alinacaklar']) <= 3)
        self.assertTrue(len(sonuc['acilan_tarifler']) >= 1)


class GecmisKaydiTesti(TestCase):
    """"Yemeği yaptım" başarılı olunca geçmiş kaydı oluşur."""
    fixtures = ['malzemeler', 'demo']

    def setUp(self):
        self.menemen = Tarif.objects.get(ad='Menemen')

    def test_basarili_dususte_kayit_olusur(self):
        stok.tariften_dus(self.menemen)
        kayit = YemekGecmisi.objects.get()
        self.assertEqual(kayit.tarif, self.menemen)
        self.assertEqual(kayit.toplam_kalori, kalori.tarif_kalorisi(self.menemen))
        self.assertGreater(kayit.toplam_kalori, 0)
        self.assertEqual(timezone.localdate(kayit.tarih), timezone.localdate())

    def test_eksik_varsa_kayit_olusmaz(self):
        StokKalemi.objects.all().delete()
        stok.tariften_dus(self.menemen)
        self.assertEqual(YemekGecmisi.objects.count(), 0)

    def test_kayit_hata_verirse_stok_da_dusmez(self):
        onceki = list(StokKalemi.objects.order_by('pk').values_list('pk', 'miktar'))
        with mock.patch('dolap.moduller.gecmis.gecmise_kaydet', side_effect=RuntimeError('disk dolu')):
            with self.assertRaises(RuntimeError):
                stok.tariften_dus(self.menemen)
        self.assertEqual(list(StokKalemi.objects.order_by('pk').values_list('pk', 'miktar')), onceki)

    def test_yaptim_butonu_kayit_olusturur(self):
        self.client.post(reverse('yemegi_yaptim', args=[self.menemen.pk]))
        self.assertEqual(YemekGecmisi.objects.count(), 1)


class IstatistikTesti(TestCase):
    """pandas analizi (moduller/istatistik.py)."""
    BUGUN = date(2026, 12, 17)

    def setUp(self):
        self.yumurta = Malzeme.objects.create(ad='yumurta', varsayilan_birim='adet', adet_gram=50)
        self.pirinc = Malzeme.objects.create(ad='pirinç', varsayilan_birim='gram')

    def _tarif(self, ad, malzeme=None, miktar=0, birim='gram'):
        tarif = Tarif.objects.create(ad=ad, yapilis='-')
        if malzeme is not None:
            TarifMalzemesi.objects.create(tarif=tarif, malzeme=malzeme, miktar=miktar, birim=birim)
        return tarif

    def _kayit(self, tarif, kac_gun_once, kcal=100):
        gun = self.BUGUN - timedelta(days=kac_gun_once)
        tarih = timezone.make_aware(datetime(gun.year, gun.month, gun.day, 12, 0))
        return YemekGecmisi.objects.create(tarif=tarif, tarih=tarih, toplam_kalori=kcal)

    def _hesapla(self):
        return istatistik.istatistikleri_hesapla(self.BUGUN)

    def test_gecmis_bossa_none(self):
        self.assertIsNone(self._hesapla())

    def test_son_14_gun_toplanir_bos_gunler_sifir(self):
        omlet = self._tarif('Omlet')
        self._kayit(omlet, 0, 300)
        self._kayit(omlet, 0, 200)
        self._kayit(omlet, 13, 100)
        self._kayit(omlet, 14, 999)   # 15. gün: grafiğe girmez
        sonuc = self._hesapla()
        gunluk = sonuc['gunluk_kalori']
        self.assertEqual(len(gunluk), 14)
        self.assertEqual(gunluk[0], (self.BUGUN - timedelta(days=13), 100))
        self.assertEqual(gunluk[-1], (self.BUGUN, 500))
        self.assertEqual(gunluk[5][1], 0)
        self.assertEqual(sonuc['toplam_yemek'], 4)      # toplam sayıya eski kayıt da girer
        self.assertEqual(sonuc['gunluk_ortalama'], 300)  # (500 + 100) / 2 dolu gün

    def test_sadece_eski_kayit_varsa_ortalama_sifir(self):
        self._kayit(self._tarif('Omlet'), 30)
        sonuc = self._hesapla()
        self.assertEqual(sonuc['gunluk_ortalama'], 0)
        self.assertEqual(sonuc['toplam_yemek'], 1)

    def test_gun_turkiye_saatine_gore(self):
        # UTC 22:30 = Türkiye'de ertesi gün 01:30
        YemekGecmisi.objects.create(tarif=self._tarif('Omlet'), toplam_kalori=50,
                                    tarih=datetime(2026, 12, 16, 22, 30, tzinfo=saat_dilimi.utc))
        self.assertEqual(self._hesapla()['gunluk_kalori'][-1], (self.BUGUN, 50))

    def test_en_cok_yapilan_5_tarif_ve_esitlik(self):
        for ad, kez in [('F', 1), ('E', 1), ('D', 1), ('C', 2), ('B', 2), ('A', 3)]:
            tarif = self._tarif(ad)
            for i in range(kez):
                self._kayit(tarif, i)
        sonuc = self._hesapla()
        self.assertEqual(sonuc['en_cok_yapilan'], [('A', 3), ('B', 2), ('C', 2), ('D', 1), ('E', 1)])
        self.assertEqual(sonuc['en_sevilen'], 'A')

    def test_tuketilen_malzeme_gram_cinsinden(self):
        omlet = self._tarif('Omlet', self.yumurta, 3, 'adet')   # 150 g
        pilav = self._tarif('Pilav', self.pirinc, 200, 'gram')
        self._kayit(omlet, 0)
        self._kayit(omlet, 1)
        self._kayit(pilav, 2)
        self.assertEqual(self._hesapla()['en_cok_tuketilen'], [('yumurta', 300), ('pirinç', 200)])

    def test_gramaji_bilinmeyen_malzeme_atlanir(self):
        gizem = Malzeme.objects.create(ad='gizem', varsayilan_birim='adet', adet_gram=0)
        self._kayit(self._tarif('Bozuk', gizem, 1, 'adet'), 0)
        sonuc = self._hesapla()
        self.assertEqual(sonuc['en_cok_tuketilen'], [])
        self.assertEqual(sonuc['toplam_yemek'], 1)


class GrafikTesti(TestCase):
    def _png_mi(self, metin):
        self.assertTrue(metin.startswith('data:image/png;base64,'))
        veri = base64.b64decode(metin.split(',', 1)[1])
        self.assertEqual(veri[:8], b'\x89PNG\r\n\x1a\n')

    def test_uc_grafik_bellekte_png_uretir(self):
        gunluk = [(date(2026, 12, 16), 0), (date(2026, 12, 17), 500)]
        self._png_mi(grafikler.kalori_grafigi(gunluk))
        self._png_mi(grafikler.tarif_grafigi([('Menemen', 3), ('Omlet', 1)]))
        self._png_mi(grafikler.malzeme_grafigi([('yumurta', 300), ('beyaz peynir', 50)]))

    def test_bos_listeyle_cokmez(self):
        self._png_mi(grafikler.malzeme_grafigi([]))

    def test_arka_uc_agg(self):
        self.assertEqual(grafikler.matplotlib.get_backend().lower(), 'agg')


class IstatistikSayfasiTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_gecmis_bossa_mesaj(self):
        yanit = self.client.get(reverse('istatistik_sayfasi'))
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Henüz yemek yapılmadı')
        self.assertNotContains(yanit, 'data:image/png')

    def test_ozet_sayilar_ve_uc_grafik(self):
        stok.tariften_dus(Tarif.objects.get(ad='Menemen'))
        yanit = self.client.get(reverse('istatistik_sayfasi'))
        self.assertContains(yanit, 'data:image/png;base64,', count=4)   # çizgi grafiğin telefon kopyası dahil
        self.assertContains(yanit, '<source media="(max-width: 700px)"')
        self.assertContains(yanit, 'toplam yapılan yemek')
        self.assertContains(yanit, 'en sevilen tarif')
        self.assertContains(yanit, 'Menemen')

    def test_menude_link_ve_aktif(self):
        yanit = self.client.get(reverse('istatistik_sayfasi'))
        self.assertRegex(yanit.content.decode(), r'(?s)class="aktif">(?:(?!</a>).)*İstatistik</a>')
        self.assertContains(self.client.get(reverse('ana_sayfa')), 'İstatistik</a>')


class GecmisFixtureTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_yukle_komutu_25_kayit_ve_bugune_tasir(self):
        call_command('gecmis_yukle', stdout=StringIO())
        call_command('gecmis_yukle', stdout=StringIO())   # ikinci kez: kayıtlar çoğalmaz
        self.assertEqual(YemekGecmisi.objects.count(), 25)
        gunler = []
        for kayit in YemekGecmisi.objects.all():
            gunler.append(timezone.localdate(kayit.tarih))
            self.assertEqual(kayit.toplam_kalori, kalori.tarif_kalorisi(kayit.tarif))
        self.assertEqual(max(gunler), timezone.localdate())
        self.assertEqual(min(gunler), timezone.localdate() - timedelta(days=13))
        self.assertEqual(len(set(gunler)), 14)

    def test_tasima_gercek_kayda_dokunmaz(self):
        eski = timezone.now() - timedelta(days=100)
        gercek = YemekGecmisi.objects.create(tarif=Tarif.objects.get(ad='Menemen'), tarih=eski)
        call_command('gecmis_yukle', stdout=StringIO())
        gercek.refresh_from_db()
        self.assertEqual(gercek.tarih, eski)

    def test_orneklerden_sonra_olusan_gercek_kayit_kaydirilmaz(self):
        call_command('gecmis_yukle', stdout=StringIO())
        stok.tariften_dus(Tarif.objects.get(ad='Menemen'))   # gerçek kayıt: numarası 1026 olur
        gercek = YemekGecmisi.objects.order_by('-pk').first()
        gercek.tarih = timezone.now() - timedelta(days=100)
        gercek.save()
        call_command('gecmis_yukle', stdout=StringIO())
        gercek.refresh_from_db()
        self.assertEqual(timezone.localdate(gercek.tarih), timezone.localdate() - timedelta(days=100))

    def test_fixture_numaralari_aralikla_ayni(self):
        with open(Path(__file__).parent / 'fixtures' / 'gecmis.json', encoding='utf-8') as dosya:
            numaralar = sorted(kayit['pk'] for kayit in json.load(dosya))
        self.assertEqual(numaralar, list(range(gecmis.DEMO_ILK_NUMARA, gecmis.DEMO_SON_NUMARA + 1)))

    def test_ornek_kayit_yoksa_sifir(self):
        self.assertEqual(gecmis.demo_tarihlerini_bugune_tasi(), 0)


def _yz_cevabi(tarifler):
    """Gemini'nin tarif önerisi cevabını taklit eden JSON metni."""
    return json.dumps(tarifler, ensure_ascii=False)


SAHTE_ONERI = {
    'ad': 'Domatesli Yumurta',
    'kategori': 'kahvalti',
    'kullanilan_malzemeler': [
        {'ad': 'domates', 'miktar': 2, 'birim': 'adet'},
        {'ad': 'Yumurta', 'miktar': 2, 'birim': 'adet'},
        {'ad': 'ejder meyvesi', 'miktar': 1, 'birim': 'adet'},   # listede yok: atılmalı
    ],
    'stokta_olmayan_malzemeler': [{'ad': 'sucuk', 'miktar': 100, 'birim': 'gram'}],
    'yapilis': ['Domatesi doğra.', 'Yumurtaları kır, pişir.'],
    'sure_dakika': 15,
}


@mock.patch('dolap.moduller.tanima_api.terminal_yaz', new=mock.Mock())   # terminale yazmasın
class TarifOnerisiAyristirmaTesti(TestCase):
    """Gemini'nin JSON cevabının kontrolü (gerçek API çağrılmaz)."""
    fixtures = ['malzemeler']

    def test_listede_olmayan_malzeme_atilir_ve_adlar_duzelir(self):
        sonuc = tarif_onerisi.cevabi_ayristir(_yz_cevabi([SAHTE_ONERI]))
        adlar = []
        for satir in sonuc[0]['malzemeler']:
            adlar.append(satir['ad'])
        self.assertEqual(adlar, ['domates', 'yumurta', 'sucuk'])   # "Yumurta" -> "yumurta"
        self.assertEqual(sonuc[0]['kategori'], 'kahvalti')
        self.assertEqual(sonuc[0]['sure_dakika'], 15)
        self.assertEqual(sonuc[0]['yapilis'], ['Domatesi doğra.', 'Yumurtaları kır, pişir.'])

    def test_turkce_karaktersiz_ad_bulunur(self):
        oneri = dict(SAHTE_ONERI, kullanilan_malzemeler=[{'ad': 'sogan', 'miktar': 1, 'birim': 'adet'}],
                     stokta_olmayan_malzemeler=[])
        self.assertEqual(tarif_onerisi.cevabi_ayristir(_yz_cevabi([oneri]))[0]['malzemeler'][0]['ad'], 'soğan')

    def test_hatali_satirlar_atlanir(self):
        oneri = dict(SAHTE_ONERI, kategori='uzay yemeği', stokta_olmayan_malzemeler=[], kullanilan_malzemeler=[
            {'ad': 'un', 'miktar': 2, 'birim': 'adet'},         # unun 1 adedi bilinmiyor
            {'ad': 'domates', 'miktar': 0, 'birim': 'adet'},    # sıfır miktar
            {'ad': 'biber', 'miktar': 'çok', 'birim': 'adet'},  # sayı değil
            {'ad': 'peynir', 'miktar': 50, 'birim': 'kilo'},    # bilinmeyen birim
            {'ad': 'soğan', 'miktar': 1, 'birim': 'adet'},
            {'ad': 'soğan', 'miktar': 5, 'birim': 'adet'},      # tekrar: ilki kalır
            {'ad': 'tuz', 'miktar': 5, 'birim': 'gram'},        # her evde var: yazılmaz
            {'ad': 'Su', 'miktar': 500, 'birim': 'gram'},
        ])
        sonuc = tarif_onerisi.cevabi_ayristir(_yz_cevabi([oneri]))
        self.assertEqual(sonuc[0]['malzemeler'], [{'ad': 'soğan', 'miktar': 1.0, 'birim': 'adet'}])
        self.assertEqual(sonuc[0]['kategori'], 'ana_yemek')   # geçersiz kategori -> Ana yemek

    def test_malzemesi_kalmayan_ya_da_adsiz_tarif_atilir_en_fazla_uc(self):
        bos = dict(SAHTE_ONERI, ad='Hayali', kullanilan_malzemeler=[{'ad': 'ejder meyvesi', 'miktar': 1,
                                                                    'birim': 'adet'}],
                   stokta_olmayan_malzemeler=[])
        adsiz = dict(SAHTE_ONERI, ad='  ')
        liste = [bos, adsiz, 'metin']
        for i in range(5):
            liste.append(dict(SAHTE_ONERI, ad=f'Tarif {i}'))
        sonuc = tarif_onerisi.cevabi_ayristir(_yz_cevabi(liste))
        self.assertEqual(len(sonuc), 3)
        self.assertEqual(sonuc[0]['ad'], 'Tarif 0')

    def test_bozuk_json_tanima_hatasi(self):
        for metin in ['Merhaba!', '{"ad": "Menemen"}', '', None]:
            with self.subTest(metin=metin):
                with self.assertRaises(tanima_api.TanimaHatasi) as hata:
                    tarif_onerisi.cevabi_ayristir(metin)
                self.assertEqual(str(hata.exception), tarif_onerisi.HATA_MESAJI)

    def test_sema_istenen_alanlari_icerir(self):
        alanlar = tarif_onerisi.CEVAP_SEMASI['items']['required']
        for alan in ['ad', 'kategori', 'kullanilan_malzemeler', 'stokta_olmayan_malzemeler',
                     'yapilis', 'sure_dakika']:
            self.assertIn(alan, alanlar)
        kategori = tarif_onerisi.CEVAP_SEMASI['items']['properties']['kategori']
        self.assertIn('corba', kategori['enum'])


@mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'sahte-anahtar', 'GEMINI_MODEL': '', 'GEMINI_YEDEK_MODEL': ''})
@mock.patch('dolap.moduller.tanima_api.terminal_yaz')
@mock.patch('dolap.moduller.tanima_api.genai.Client')
class TarifOnerisiApiTesti(TestCase):
    """tarif_oner: mevcut Gemini yolunu (yedek model, zaman aşımı, terminal) kullanır. Gerçek API çağrılmaz."""
    fixtures = ['malzemeler', 'demo']

    def _oner(self):
        return tarif_onerisi.tarif_oner(list(stok.stok_listesi()))

    def test_prompta_stok_miktarlari_ve_malzeme_listesi_gider(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.return_value = mock.Mock(text=_yz_cevabi([SAHTE_ONERI]))
        sonuc = self._oner()
        self.assertEqual(sonuc[0]['ad'], 'Domatesli Yumurta')

        cagri = sahte_istemci.return_value.models.generate_content.call_args
        prompt = cagri.kwargs['contents'][0]
        self.assertIn('- domates: 3 adet', prompt)
        self.assertIn('- peynir: 200 g', prompt)
        self.assertIn('pirinç (gram)', prompt)          # kullanılabilecek malzemeler, birimleriyle
        self.assertIn('Menemen', prompt)                # bilinen tarifler önerilmesin
        self.assertEqual(cagri.kwargs['config'].response_schema, tarif_onerisi.CEVAP_SEMASI)
        self.assertEqual(cagri.kwargs['model'], 'gemini-3.8-flash')
        self.assertEqual(sahte_istemci.call_args.kwargs['http_options'].timeout,
                         tanima_api.ZAMAN_ASIMI_SANIYE * 1000)
        self.assertIn('Tarif önerisi', sahte_yaz.call_args.args[1])

    def test_503te_yedek_modelle_dener(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.side_effect = [
            _kodlu_hata(503), mock.Mock(text=_yz_cevabi([SAHTE_ONERI]))]
        self.assertEqual(len(self._oner()), 1)
        modeller = []
        for cagri in sahte_istemci.return_value.models.generate_content.call_args_list:
            modeller.append(cagri.kwargs['model'])
        self.assertEqual(modeller, ['gemini-3.8-flash', 'gemini-3.5-flash-lite'])

    def test_servis_hatasi_turkce_mesaj(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.side_effect = ConnectionError('ağ yok')
        with self.assertRaises(tanima_api.TanimaHatasi) as hata:
            self._oner()
        self.assertEqual(str(hata.exception), tarif_onerisi.HATA_MESAJI)

    def test_zaman_asimi_mesaji(self, sahte_istemci, sahte_yaz):
        class ReadTimeout(Exception):
            pass
        sahte_istemci.return_value.models.generate_content.side_effect = ReadTimeout('yavaş')
        with self.assertRaises(tanima_api.TanimaHatasi) as hata:
            self._oner()
        self.assertIn('20 saniyede cevap vermedi', str(hata.exception))

    def test_uygun_tarif_cikmazsa_mesaj(self, sahte_istemci, sahte_yaz):
        sahte_istemci.return_value.models.generate_content.return_value = mock.Mock(text='[]')
        with self.assertRaises(tanima_api.TanimaHatasi) as hata:
            self._oner()
        self.assertEqual(str(hata.exception), tarif_onerisi.BOS_CEVAP_MESAJI)

    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': ''})
    def test_anahtar_yoksa_api_cagrilmaz(self, sahte_istemci, sahte_yaz):
        with self.assertRaises(tanima_api.TanimaHatasi):
            self._oner()
        sahte_istemci.assert_not_called()


@mock.patch('dolap.moduller.tanima_api.terminal_yaz', new=mock.Mock())   # terminale yazmasın
class TarifOnerisiKartTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def _kart(self, oneri=SAHTE_ONERI):
        oneriler = tarif_onerisi.cevabi_ayristir(_yz_cevabi([oneri]))
        return tarif_onerisi.onerileri_hazirla(oneriler, stok.stok_sozlugu())[0]

    def test_stokta_olan_ve_eksik_gercek_stokla_ayrilir(self):
        # Model "kullanılan" dese bile 5 yumurta stokta (2) yok: eksik sayılır
        oneri = dict(SAHTE_ONERI, kullanilan_malzemeler=[{'ad': 'domates', 'miktar': 2, 'birim': 'adet'},
                                                         {'ad': 'yumurta', 'miktar': 5, 'birim': 'adet'}])
        kart = self._kart(oneri)
        self.assertEqual(kart['stokta'], ['Domates: 2 adet'])
        self.assertEqual(len(kart['eksik']), 2)
        self.assertIn('Yumurta: 5 adet', kart['eksik'][0])
        self.assertIn('Sucuk: 100 g', kart['eksik'][1])
        self.assertEqual(kart['emoji'], '🍳')              # Kahvaltılık kategorisinin emojisi
        self.assertEqual(kart['kategori_adi'], 'Kahvaltılık')
        self.assertIsNone(kart['kayitli_tarif'])

    def test_kaydet_normal_tarif_olusturur(self):
        oneri = tarif_onerisi.cevabi_ayristir(_yz_cevabi([SAHTE_ONERI]))[0]
        tarif, yeni_mi = tarif_onerisi.tarife_kaydet(oneri)
        self.assertTrue(yeni_mi)
        self.assertEqual(tarif.kategori, 'kahvalti')
        self.assertEqual(tarif.fotograf, '')
        self.assertEqual(tarif.yapilis, '1. Domatesi doğra.\n2. Yumurtaları kır, pişir.')
        self.assertIn('15 dakika', tarif.aciklama)
        self.assertEqual(tarif.malzemeler.count(), 3)
        # Normal tarif gibi stokla karşılaştırılabilir: sadece sucuk eksik
        eksikler = tarif_eslestirme.eksikleri_bul(tarif, stok.stok_sozlugu())
        self.assertEqual(len(eksikler), 1)
        self.assertEqual(eksikler[0]['ad'], 'sucuk')

    def test_ayni_adli_tarif_tekrar_kaydedilmez(self):
        oneri = tarif_onerisi.cevabi_ayristir(_yz_cevabi([dict(SAHTE_ONERI, ad='MENEMEN')]))[0]
        once = Tarif.objects.count()
        tarif, yeni_mi = tarif_onerisi.tarife_kaydet(oneri)
        self.assertFalse(yeni_mi)
        self.assertEqual(tarif.ad, 'Menemen')
        self.assertEqual(Tarif.objects.count(), once)
        self.assertEqual(self._kart(dict(SAHTE_ONERI, ad='menemen'))['kayitli_tarif'], tarif)


@mock.patch('dolap.moduller.tanima_api.terminal_yaz', new=mock.Mock())   # terminale yazmasın
class TarifOnerisiSayfaTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def _sor(self):
        oneriler = tarif_onerisi.cevabi_ayristir(_yz_cevabi([SAHTE_ONERI, dict(SAHTE_ONERI, ad='Sucuklu Tost')]))
        with mock.patch('dolap.moduller.tarif_onerisi.tarif_oner', return_value=oneriler) as sahte:
            yanit = self.client.post(reverse('tarif_onerileri'), follow=True)
        return yanit, sahte

    def test_tarifler_sayfasinda_dugme_ve_bekleme_yazisi(self):
        yanit = self.client.get(reverse('tarifler_sayfasi'))
        self.assertContains(yanit, 'Yapay zekâya sor')
        self.assertContains(yanit, 'Tarifler düşünülüyor...')
        self.assertContains(yanit, f'action="{reverse("tarif_onerileri")}"')

    def test_oneriler_kart_olarak_gorunur(self):
        yanit, sahte = self._sor()
        sahte.assert_called_once()
        self.assertContains(yanit, 'Domatesli Yumurta')
        self.assertContains(yanit, 'Sucuklu Tost')
        self.assertContains(yanit, '<li class="stokta">Domates: 2 adet</li>', html=True)
        self.assertContains(yanit, 'class="eksik"', count=3)   # açıklama + 2 karttaki sucuk
        self.assertContains(yanit, 'Tariflerime kaydet', count=2)
        self.assertContains(yanit, 'yaklaşık 15 dakika')

    def test_sayfa_yenilenince_api_tekrar_cagrilmaz(self):
        self._sor()
        with mock.patch('dolap.moduller.tarif_onerisi.tarif_oner') as sahte:
            yanit = self.client.get(reverse('tarif_onerileri'))
        sahte.assert_not_called()
        self.assertContains(yanit, 'Domatesli Yumurta')

    def test_oneri_yokken_sayfa_tariflere_doner(self):
        yanit = self.client.get(reverse('tarif_onerileri'))
        self.assertRedirects(yanit, reverse('tarifler_sayfasi'))

    def test_hata_olursa_turkce_mesaj_sayfa_cokmez(self):
        hata = tanima_api.TanimaHatasi(tarif_onerisi.HATA_MESAJI)
        with mock.patch('dolap.moduller.tarif_onerisi.tarif_oner', side_effect=hata):
            yanit = self.client.post(reverse('tarif_onerileri'), follow=True)
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Yapay zekâ şu an tarif öneremiyor')
        self.assertContains(yanit, 'Menemen')   # tarifler sayfası normal çalışıyor

    @mock.patch.dict(os.environ, {'GEMINI_API_KEY': ''})
    @mock.patch('dolap.moduller.tanima_api.terminal_yaz')
    def test_anahtar_yoksa_mesaj(self, sahte_yaz):
        yanit = self.client.post(reverse('tarif_onerileri'), follow=True)
        self.assertContains(yanit, 'Yapay zekâ şu an tarif öneremiyor')

    def test_bos_stokta_api_cagrilmaz(self):
        StokKalemi.objects.all().delete()
        with mock.patch('dolap.moduller.tarif_onerisi.tarif_oner') as sahte:
            yanit = self.client.post(reverse('tarif_onerileri'), follow=True)
        sahte.assert_not_called()
        self.assertContains(yanit, 'Dolabın boş')

    def test_kaydet_ve_ikinci_kez_kaydetmez(self):
        self._sor()
        once = Tarif.objects.count()
        yanit = self.client.post(reverse('tarif_onerisini_kaydet', args=[0]), follow=True)
        self.assertContains(yanit, 'Domatesli Yumurta tariflerine kaydedildi.')
        self.assertContains(yanit, 'Tariflerinde var')
        self.assertContains(yanit, 'Tariflerime kaydet', count=1)   # diğer kart hâlâ kaydedilebilir

        yanit = self.client.post(reverse('tarif_onerisini_kaydet', args=[0]), follow=True)
        self.assertContains(yanit, 'zaten var, tekrar kaydedilmedi')
        self.assertEqual(Tarif.objects.count(), once + 1)

        # Kaydedilen tarif Tarifler sayfasında fotoğrafsız, kategori emojisiyle görünür
        tarif = Tarif.objects.get(ad='Domatesli Yumurta')
        self.assertContains(self.client.get(reverse('tarif_detay', args=[tarif.pk])), 'Domatesli Yumurta')

    def test_olmayan_oneri_numarasi_cokmez(self):
        yanit = self.client.post(reverse('tarif_onerisini_kaydet', args=[7]), follow=True)
        self.assertContains(yanit, 'Bu öneri artık yok')

    def test_kaydet_get_ile_kaydetmez(self):
        self._sor()
        once = Tarif.objects.count()
        self.client.get(reverse('tarif_onerisini_kaydet', args=[0]))
        self.assertEqual(Tarif.objects.count(), once)


class KategoriEmojisiTesti(TestCase):
    def test_adda_kelime_yoksa_kategori_emojisi(self):
        self.assertEqual(emoji.tarif_emojisi('Anneannemin Yemeği', 'corba'), '🥣')
        self.assertEqual(emoji.tarif_emojisi('Peynirli Makarna', 'corba'), '🍝')   # ad önce gelir
        self.assertEqual(emoji.tarif_emojisi('Anneannemin Yemeği'), '🍽️')
        self.assertEqual(emoji.kategori_emojisi('bilinmeyen'), '🍽️')


class DemoHazirlaTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_provadan_sonra_demo_stogu_geri_gelir(self):
        # Prova: Menemen yapılınca yumurta biter (kayıt silinir), sonra yeniden eklenir, bir de sucuk eklenir.
        # Bu durumda "loaddata demo" UNIQUE hatası verirdi.
        stok.tariften_dus(Tarif.objects.get(ad='Menemen'))
        stok.stoga_ekle('yumurta', 4, 'adet')
        stok.stoga_ekle('sucuk', 1, 'adet')

        call_command('demo_hazirla', stdout=StringIO())

        adlar = sorted(StokKalemi.objects.values_list('malzeme__ad', flat=True))
        self.assertEqual(len(adlar), 8)
        self.assertNotIn('sucuk', adlar)
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='yumurta').miktar, 2)
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='domates').miktar, 3)
        self.assertEqual(YemekGecmisi.objects.filter(pk__gte=1001, pk__lte=1025).count(), 25)
        self.assertEqual(YemekGecmisi.objects.count(), 26)   # provadaki gerçek kayıt silinmez

    def test_fotograflar_demo_hazirlada_silinmez(self):
        # Demo verisindeki her tarifin fotoğrafı var ve dosyası diskte duruyor
        call_command('demo_hazirla', stdout=StringIO())
        self.assertEqual(Tarif.objects.filter(fotograf='').count(), 0)
        for tarif in Tarif.objects.all():
            self.assertTrue((Path('dolap/static') / tarif.fotograf).exists(), tarif.ad)

    def test_fotograf_bilgisi_loaddata_ile_geri_gelir(self):
        # Bir tarifin fotoğrafı silinse bile demo.json'u yeniden yükleyince geri gelir
        Tarif.objects.filter(ad='Çılbır').update(fotograf='', fotograf_yazar='')
        call_command('loaddata', 'demo', verbosity=0)
        cilbir = Tarif.objects.get(ad='Çılbır')
        self.assertEqual(cilbir.fotograf, 'dolap/tarifler/cilbir.jpg')
        self.assertEqual(cilbir.fotograf_yazar, 'Elle eklendi')

    def test_elle_eklenen_fotograf_kaynak_tablosunda_not_olur(self):
        from .moduller import vikipedi
        satirlar = vikipedi.kaynak_tablosu(Tarif.objects.filter(ad='Çılbır'), '2026-12-17').splitlines()
        self.assertIn('| Çılbır | `cilbir.jpg` | elle eklendi (Vikipedi/Pexels) | Elle eklendi | Vikipedi/Pexels |',
                      satirlar)

    def test_yapay_zeka_tarifi_silinmez(self):
        Tarif.objects.create(ad='Kendi Tarifim', yapilis='-')
        call_command('demo_hazirla', stdout=StringIO())
        self.assertTrue(Tarif.objects.filter(ad='Kendi Tarifim').exists())


# ---------- Porsiyon ayarı ----------


class PorsiyonModulTesti(TestCase):
    def test_kisi_sayisi_gecerliyse_okunur(self):
        self.assertEqual(porsiyon.kisi_sayisi_oku('4', 2), 4)
        self.assertEqual(porsiyon.kisi_sayisi_oku('1', 2), 1)
        self.assertEqual(porsiyon.kisi_sayisi_oku('6', 2), 6)

    def test_gecersiz_kisi_sayisi_varsayilana_doner(self):
        for deger in [None, '', 'abc', '0', '7', '-1', '2.5']:
            self.assertEqual(porsiyon.kisi_sayisi_oku(deger, 3), 3, deger)

    def test_secenekler_1den_6ya(self):
        self.assertEqual(porsiyon.kisi_secenekleri(), [1, 2, 3, 4, 5, 6])

    def test_ayni_kisi_sayisinda_miktar_degismez(self):
        self.assertEqual(porsiyon.olcekle(0.5, 2, 2), 0.5)     # yuvarlanmaz
        self.assertEqual(porsiyon.olcekle(12.5, 4, 4), 12.5)

    def test_buyutme(self):
        self.assertEqual(porsiyon.olcekle(2, 2, 4), 4)
        self.assertEqual(porsiyon.olcekle(200, 4, 6), 300)

    def test_bucuk_adet_yukari_yuvarlanir(self):
        # 2 kişilik tarifte 3 yumurta, 3 kişi için 4.5 -> 5 (1.5 yumurta olmaz)
        self.assertEqual(porsiyon.olcekle(3, 2, 3), 5)
        self.assertEqual(porsiyon.olcekle(3, 2, 1), 2)          # 1.5 -> 2

    def test_bucugun_alti_asagi_yuvarlanir(self):
        self.assertEqual(porsiyon.olcekle(4, 5, 3), 2)          # 2.4 -> 2

    def test_en_az_bir_adet(self):
        self.assertEqual(porsiyon.olcekle(1, 4, 1), 1)          # 0.25 soğan -> 1

    def test_gram_tam_sayiya_yuvarlanir(self):
        self.assertEqual(porsiyon.olcekle(75, 2, 1), 38)        # 37.5 -> 38
        self.assertEqual(porsiyon.olcekle(10, 4, 3), 8)         # 7.5 -> 8
        self.assertEqual(porsiyon.olcekle(3, 6, 1), 1)          # 0.5 g -> en az 1 g

    def test_sonuc_tam_sayi_olarak_yazilir(self):
        self.assertEqual(birimler.miktar_yazisi(porsiyon.olcekle(75, 2, 1), 'gram'), '38 g')


class PorsiyonHesapTesti(TestCase):
    """eksikleri_bul, tariften_dus ve kalori kişi sayısına göre hesaplanır."""

    def setUp(self):
        self.yumurta = Malzeme.objects.create(ad='yumurta', adet_gram=50, kalori_100g=150)
        self.peynir = Malzeme.objects.create(ad='peynir', varsayilan_birim='gram', kalori_100g=300)
        self.omlet = Tarif.objects.create(ad='Omlet', yapilis='...', porsiyon=2)
        TarifMalzemesi.objects.create(tarif=self.omlet, malzeme=self.yumurta, miktar=3, birim='adet')
        TarifMalzemesi.objects.create(tarif=self.omlet, malzeme=self.peynir, miktar=50, birim='gram')

    def _miktar(self, ad):
        return StokKalemi.objects.get(malzeme__ad=ad).miktar

    def test_yeni_tarifin_varsayilan_porsiyonu_2(self):
        self.assertEqual(Tarif.objects.create(ad='Deneme', yapilis='...').porsiyon, 2)

    def test_olcekli_malzemeler_varsayilanda_degismez(self):
        liste = porsiyon.olcekli_malzemeler(self.omlet)
        self.assertEqual([(s['malzeme'].ad, s['miktar'], s['birim']) for s in liste],
                         [('yumurta', 3, 'adet'), ('peynir', 50, 'gram')])

    def test_eksikleri_bul_kisi_verilmezse_eskisi_gibi(self):
        stok.stoga_ekle('yumurta', 3, 'adet')
        stok.stoga_ekle('peynir', 50, 'gram')
        self.assertEqual(tarif_eslestirme.eksikleri_bul(self.omlet, stok.stok_sozlugu()), [])
        self.assertEqual(tarif_eslestirme.eksikleri_bul(self.omlet, stok.stok_sozlugu(), 2), [])

    def test_eksikleri_bul_kisi_sayisina_gore(self):
        stok.stoga_ekle('yumurta', 3, 'adet')
        stok.stoga_ekle('peynir', 50, 'gram')
        eksikler = tarif_eslestirme.eksikleri_bul(self.omlet, stok.stok_sozlugu(), 4)
        self.assertEqual(len(eksikler), 2)
        self.assertEqual(eksikler[0]['ad'], 'yumurta')
        self.assertEqual(eksikler[0]['gereken'], 6)
        self.assertEqual(eksikler[0]['eksik'], 3)
        self.assertEqual(eksikler[1]['gereken'], 100)
        self.assertEqual(eksikler[1]['eksik'], 50)

    def test_az_kisi_icin_stok_yeter(self):
        stok.stoga_ekle('yumurta', 2, 'adet')     # 1 kişi: 1.5 -> 2 yumurta
        stok.stoga_ekle('peynir', 25, 'gram')
        self.assertEqual(tarif_eslestirme.eksikleri_bul(self.omlet, stok.stok_sozlugu(), 1), [])

    def test_tariften_dus_kisi_sayisina_gore(self):
        stok.stoga_ekle('yumurta', 10, 'adet')
        stok.stoga_ekle('peynir', 500, 'gram')
        self.assertEqual(stok.tariften_dus(self.omlet, 4), (True, []))
        self.assertEqual(self._miktar('yumurta'), 4)     # 10 - 6
        self.assertEqual(self._miktar('peynir'), 400)    # 500 - 100

    def test_tariften_dus_kisi_verilmezse_eskisi_gibi(self):
        stok.stoga_ekle('yumurta', 10, 'adet')
        stok.stoga_ekle('peynir', 500, 'gram')
        stok.tariften_dus(self.omlet)
        self.assertEqual(self._miktar('yumurta'), 7)
        self.assertEqual(self._miktar('peynir'), 450)

    def test_cok_kisi_icin_yetmezse_hicbir_sey_dusmez(self):
        stok.stoga_ekle('yumurta', 5, 'adet')        # 4 kişi için 6 lazım
        stok.stoga_ekle('peynir', 500, 'gram')
        basarili, eksikler = stok.tariften_dus(self.omlet, 4)
        self.assertFalse(basarili)
        self.assertEqual(eksikler[0]['eksik'], 1)
        self.assertEqual(self._miktar('yumurta'), 5)
        self.assertEqual(self._miktar('peynir'), 500)
        self.assertEqual(YemekGecmisi.objects.count(), 0)

    def test_tarif_kalorisi_kisi_sayisina_gore(self):
        # 2 kişi: 150 g yumurta (225 kcal) + 50 g peynir (150 kcal) = 375
        self.assertEqual(kalori.tarif_kalorisi(self.omlet), 375)
        self.assertEqual(kalori.tarif_kalorisi(self.omlet, 2), 375)
        # 4 kişi: 300 g yumurta (450) + 100 g peynir (300) = 750
        self.assertEqual(kalori.tarif_kalorisi(self.omlet, 4), 750)

    def test_gecmis_kaydina_secilen_kisinin_kalorisi_yazilir(self):
        stok.stoga_ekle('yumurta', 10, 'adet')
        stok.stoga_ekle('peynir', 500, 'gram')
        stok.tariften_dus(self.omlet, 4)
        self.assertEqual(YemekGecmisi.objects.get().toplam_kalori, 750)


class PorsiyonSayfaTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def setUp(self):
        StokKalemi.objects.all().delete()
        self.menemen = Tarif.objects.get(ad='Menemen')   # 2 kişilik: 2 yumurta, 2 domates, 1 biber, 1 soğan, 10 g zeytinyağı
        self.adres = reverse('tarif_detay', args=[self.menemen.pk])

    def _stokla(self, carpan):
        stok.stoga_ekle('yumurta', 2 * carpan, 'adet')
        stok.stoga_ekle('domates', 2 * carpan, 'adet')
        stok.stoga_ekle('biber', 1 * carpan, 'adet')
        stok.stoga_ekle('soğan', 1 * carpan, 'adet')
        stok.stoga_ekle('zeytinyağı', 10 * carpan, 'gram')

    def test_demo_tariflerinin_porsiyonu_1_ile_6_arasi(self):
        for tarif in Tarif.objects.all():
            self.assertTrue(1 <= tarif.porsiyon <= 6, tarif.ad)
        self.assertEqual(self.menemen.porsiyon, 2)

    def test_adres_parametresi_yoksa_tarifin_porsiyonu(self):
        cevap = self.client.get(self.adres)
        self.assertEqual(cevap.context['kisi'], 2)
        self.assertContains(cevap, '10 g')

    def test_kisi_secilince_miktarlar_buyur(self):
        cevap = self.client.get(self.adres + '?kisi=4')
        self.assertEqual(cevap.context['kisi'], 4)
        self.assertContains(cevap, '20 g')
        self.assertContains(cevap, '4 adet')
        self.assertContains(cevap, 'name="kisi" value="4"')

    def test_kalori_kisi_sayisina_gore(self):
        iki = self.client.get(self.adres).context['tahmini_kalori']
        dort = self.client.get(self.adres + '?kisi=4').context['tahmini_kalori']
        self.assertEqual(iki, kalori.tarif_kalorisi(self.menemen))
        self.assertEqual(dort, kalori.tarif_kalorisi(self.menemen, 4))
        self.assertGreater(dort, iki)

    def test_stok_durumu_kisi_sayisina_gore(self):
        self._stokla(1)   # 2 kişilik kadar stok
        self.assertTrue(self.client.get(self.adres + '?kisi=2').context['yapilabilir'])
        cevap = self.client.get(self.adres + '?kisi=4')
        self.assertFalse(cevap.context['yapilabilir'])
        self.assertContains(cevap, '2 adet eksik')

    def test_gecersiz_kisi_varsayilana_doner(self):
        self.assertEqual(self.client.get(self.adres + '?kisi=abc').context['kisi'], 2)
        self.assertEqual(self.client.get(self.adres + '?kisi=9').context['kisi'], 2)

    def test_yemegi_yaptim_secilen_kisiye_gore_duser(self):
        self._stokla(3)   # 6 yumurta
        cevap = self.client.post(reverse('yemegi_yaptim', args=[self.menemen.pk]), {'kisi': '4'})
        self.assertRedirects(cevap, reverse('stok_sayfasi'))
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='yumurta').miktar, 2)   # 6 - 4
        self.assertEqual(YemekGecmisi.objects.latest('pk').toplam_kalori, kalori.tarif_kalorisi(self.menemen, 4))

    def test_yemegi_yaptim_yetmezse_stok_degismez_ve_kisi_korunur(self):
        self._stokla(1)
        cevap = self.client.post(reverse('yemegi_yaptim', args=[self.menemen.pk]), {'kisi': '4'})
        self.assertEqual(cevap.status_code, 200)
        self.assertEqual(cevap.context['kisi'], 4)
        self.assertEqual(StokKalemi.objects.get(malzeme__ad='yumurta').miktar, 2)


class AlisverisListesiTestVerisi(TestCase):
    """Alışveriş listesi testlerinin ortak verisi: yumurta (1 adet = 50 g), un (adetsiz), Omlet tarifi (2 kişilik)."""

    def setUp(self):
        self.yumurta = Malzeme.objects.create(ad='yumurta', varsayilan_birim='adet', adet_gram=50)
        self.un = Malzeme.objects.create(ad='un', varsayilan_birim='gram', adet_gram=0)
        self.omlet = Tarif.objects.create(ad='Omlet', yapilis='-', porsiyon=2)
        TarifMalzemesi.objects.create(tarif=self.omlet, malzeme=self.yumurta, miktar=4, birim='adet')
        TarifMalzemesi.objects.create(tarif=self.omlet, malzeme=self.un, miktar=100, birim='gram')


class AlisverisListesiModulTesti(AlisverisListesiTestVerisi):
    """moduller/alisveris_listesi.py"""

    def test_yeni_urun_satir_acar(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 6, 'adet')
        kalem = AlisverisKalemi.objects.get()
        self.assertEqual((kalem.malzeme, kalem.miktar, kalem.birim, kalem.alindi), (self.yumurta, 6, 'adet', False))

    def test_ayni_malzeme_miktari_toplar_yeni_satir_acmaz(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 2, 'adet')
        alisveris_listesi.listeye_ekle(self.yumurta, 3, 'adet')
        self.assertEqual(AlisverisKalemi.objects.count(), 1)
        self.assertEqual(AlisverisKalemi.objects.get().miktar, 5)

    def test_farkli_birimler_gram_uzerinden_toplanir(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 2, 'adet')      # 100 g
        alisveris_listesi.listeye_ekle(self.yumurta, 25, 'gram')     # 25 g = 0.5 adet
        kalem = AlisverisKalemi.objects.get()
        self.assertEqual(kalem.birim, 'adet')                         # satırın birimi değişmez
        self.assertAlmostEqual(kalem.miktar, 2.5)

    def test_gramaji_bilinmeyen_malzemede_birim_farki_hata_verir(self):
        alisveris_listesi.listeye_ekle(self.un, 500, 'gram')
        with self.assertRaises(ValueError):
            alisveris_listesi.listeye_ekle(self.un, 1, 'adet')
        self.assertEqual(AlisverisKalemi.objects.get().miktar, 500)   # satır değişmedi

    def test_gecersiz_miktar_ve_birim(self):
        with self.assertRaises(ValueError):
            alisveris_listesi.listeye_ekle(self.yumurta, 0, 'adet')
        with self.assertRaises(ValueError):
            alisveris_listesi.listeye_ekle(self.yumurta, 1, 'litre')
        self.assertEqual(AlisverisKalemi.objects.count(), 0)

    def test_coklu_ekleme_atomiktir(self):
        satirlar = [{'malzeme': self.yumurta, 'miktar': 2, 'birim': 'adet'},
                    {'malzeme': self.un, 'miktar': -5, 'birim': 'gram'}]   # ikincisi hatalı
        with self.assertRaises(ValueError):
            alisveris_listesi.coklu_listeye_ekle(satirlar)
        self.assertEqual(AlisverisKalemi.objects.count(), 0)   # birincisi de geri alındı

    def test_isaretle_tersine_cevirir(self):
        kalem = alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        alisveris_listesi.isaretle(kalem)
        self.assertTrue(AlisverisKalemi.objects.get().alindi)
        alisveris_listesi.isaretle(kalem)
        self.assertFalse(AlisverisKalemi.objects.get().alindi)

    def test_liste_alinmamislar_once_sonra_ada_gore(self):
        yumurta = alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        alisveris_listesi.listeye_ekle(self.un, 1, 'gram')
        alisveris_listesi.isaretle(AlisverisKalemi.objects.get(malzeme=self.un))
        adlar = [k.malzeme.ad for k in alisveris_listesi.kalemler()]
        self.assertEqual(adlar, ['yumurta', 'un'])   # alınan "un" sona geçti
        self.assertEqual(yumurta.malzeme.ad, 'yumurta')

    def test_sil(self):
        kalem = alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        alisveris_listesi.sil(kalem)
        self.assertEqual(alisveris_listesi.kalem_sayisi(), 0)

    def test_eksikler_kisi_sayisina_gore_eklenir(self):
        sayi = alisveris_listesi.eksikleri_listeye_ekle(self.omlet, 4)   # tarif 2 kişilik: miktarlar 2 katı
        self.assertEqual(sayi, 2)
        self.assertEqual(AlisverisKalemi.objects.get(malzeme=self.yumurta).miktar, 8)
        self.assertEqual(AlisverisKalemi.objects.get(malzeme=self.un).miktar, 200)

    def test_sadece_eksik_olan_eklenir(self):
        stok.stoga_ekle('yumurta', 10, 'adet')   # yumurta yeter
        sayi = alisveris_listesi.eksikleri_listeye_ekle(self.omlet, 2)
        self.assertEqual(sayi, 1)
        self.assertFalse(AlisverisKalemi.objects.filter(malzeme=self.yumurta).exists())

    def test_ikinci_ekleme_toplanir(self):
        alisveris_listesi.eksikleri_listeye_ekle(self.omlet, 2)
        alisveris_listesi.eksikleri_listeye_ekle(self.omlet, 2)
        self.assertEqual(AlisverisKalemi.objects.count(), 2)
        self.assertEqual(AlisverisKalemi.objects.get(malzeme=self.yumurta).miktar, 8)

    def test_eksik_yoksa_sifir_doner(self):
        stok.stoga_ekle('yumurta', 10, 'adet')
        stok.stoga_ekle('un', 1000, 'gram')
        self.assertEqual(alisveris_listesi.eksikleri_listeye_ekle(self.omlet, 2), 0)
        self.assertEqual(AlisverisKalemi.objects.count(), 0)

    def test_alinanlar_stoga_gecer_isaretsizler_kalir(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 6, 'adet')
        alisveris_listesi.listeye_ekle(self.un, 500, 'gram')
        alisveris_listesi.isaretle(AlisverisKalemi.objects.get(malzeme=self.yumurta))

        sayi = alisveris_listesi.alinanlari_dolaba_ekle()

        self.assertEqual(sayi, 1)
        self.assertEqual(StokKalemi.objects.get(malzeme=self.yumurta).miktar, 6)
        self.assertFalse(StokKalemi.objects.filter(malzeme=self.un).exists())
        self.assertEqual([k.malzeme.ad for k in AlisverisKalemi.objects.all()], ['un'])   # sadece işaretsiz kaldı

    def test_stokta_varsa_alinan_miktar_toplanir(self):
        stok.stoga_ekle('yumurta', 2, 'adet')
        alisveris_listesi.listeye_ekle(self.yumurta, 100, 'gram')   # 2 adet
        alisveris_listesi.isaretle(AlisverisKalemi.objects.get())
        alisveris_listesi.alinanlari_dolaba_ekle()
        self.assertEqual(StokKalemi.objects.get(malzeme=self.yumurta).miktar, 4)

    def test_isaretli_yoksa_hata(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        with self.assertRaises(ValueError):
            alisveris_listesi.alinanlari_dolaba_ekle()

    def test_bir_urun_hata_verirse_hicbiri_eklenmez(self):
        # "un" stokta gram olarak var; listede 1 adet un var ama 1 adetin gramı bilinmiyor -> çevrilemez
        stok.stoga_ekle('un', 300, 'gram')
        AlisverisKalemi.objects.create(malzeme=self.un, miktar=1, birim='adet', alindi=True)
        # Sıra ada göre: önce "un" (hata verir), "yumurta" hiç denenmez. Hatanın sonda olduğu senaryo bir alttaki testte.
        AlisverisKalemi.objects.create(malzeme=self.yumurta, miktar=3, birim='adet', alindi=True)
        with self.assertRaises(ValueError):
            alisveris_listesi.alinanlari_dolaba_ekle()
        self.assertFalse(StokKalemi.objects.filter(malzeme=self.yumurta).exists())
        self.assertEqual(StokKalemi.objects.get(malzeme=self.un).miktar, 300)
        self.assertEqual(AlisverisKalemi.objects.count(), 2)

    def test_hata_sondaysa_onceki_eklemeler_geri_alinir(self):
        # Önce sıradaki "bal" (hatasız) eklenir, sonra "un" hata verir: "bal" da geri alınmalı
        bal = Malzeme.objects.create(ad='bal', varsayilan_birim='gram')
        stok.stoga_ekle('un', 300, 'gram')
        AlisverisKalemi.objects.create(malzeme=bal, miktar=200, birim='gram', alindi=True)
        AlisverisKalemi.objects.create(malzeme=self.un, miktar=1, birim='adet', alindi=True)
        with self.assertRaises(ValueError):
            alisveris_listesi.alinanlari_dolaba_ekle()
        self.assertFalse(StokKalemi.objects.filter(malzeme=bal).exists())   # geri alındı
        self.assertEqual(AlisverisKalemi.objects.count(), 2)                 # liste de aynı

    def test_ozet_listedeki_sayisi(self):
        self.assertEqual(ozet.ana_sayfa_ozeti()['listedeki_sayisi'], 0)
        alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        alisveris_listesi.listeye_ekle(self.un, 1, 'gram')
        self.assertEqual(ozet.ana_sayfa_ozeti()['listedeki_sayisi'], 2)


class AlisverisSayfaTesti(AlisverisListesiTestVerisi):
    """/alisveris/ sayfası ve ona bağlanan düğmeler."""

    def test_bos_liste_ve_menu_baglantisi(self):
        yanit = self.client.get(reverse('alisveris_sayfasi'))
        self.assertEqual(yanit.status_code, 200)
        self.assertContains(yanit, 'Listen boş')
        self.assertContains(yanit, 'Alışveriş listem</h1>')
        self.assertContains(yanit, 'href="/alisveris/" class="aktif"')   # menüde bulunulan sayfa vurgulanır

    def test_menu_her_sayfada_var(self):
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertContains(yanit, reverse('alisveris_sayfasi'))

    def test_formdan_ekleme_ve_toplama(self):
        veri = {'malzeme': self.yumurta.pk, 'miktar': '3', 'birim': 'adet'}
        yanit = self.client.post(reverse('alisveris_sayfasi'), veri)
        self.assertRedirects(yanit, reverse('alisveris_sayfasi'))
        self.client.post(reverse('alisveris_sayfasi'), veri)
        self.assertEqual(AlisverisKalemi.objects.count(), 1)
        self.assertEqual(AlisverisKalemi.objects.get().miktar, 6)

    def test_gecersiz_form_eklemez(self):
        yanit = self.client.post(reverse('alisveris_sayfasi'),
                                 {'malzeme': self.yumurta.pk, 'miktar': '0', 'birim': 'adet'})
        self.assertEqual(yanit.status_code, 200)
        self.assertEqual(AlisverisKalemi.objects.count(), 0)

    def test_birim_hatasi_mesaj_gosterir(self):
        alisveris_listesi.listeye_ekle(self.un, 500, 'gram')
        yanit = self.client.post(reverse('alisveris_sayfasi'),
                                 {'malzeme': self.un.pk, 'miktar': '1', 'birim': 'adet'})
        self.assertContains(yanit, 'kaç gram olduğu bilinmiyor')

    def test_liste_gorunumu_ve_ustu_cizili_sinifi(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 6, 'adet')
        alisveris_listesi.listeye_ekle(self.un, 500, 'gram')
        alisveris_listesi.isaretle(AlisverisKalemi.objects.get(malzeme=self.un))
        yanit = self.client.get(reverse('alisveris_sayfasi'))
        self.assertContains(yanit, 'Yumurta')
        self.assertContains(yanit, '6 adet')
        self.assertContains(yanit, '500 g')
        self.assertContains(yanit, 'alisveris-satiri alindi', count=1)   # sadece işaretli olan
        self.assertContains(yanit, 'Alınanları dolaba ekle (1)')

    def test_alinan_yokken_dolaba_ekle_dugmesi_kapali(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        yanit = self.client.get(reverse('alisveris_sayfasi'))
        self.assertContains(yanit, 'disabled')

    def test_isaretle_post_ile_degisir_get_ile_degismez(self):
        kalem = alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        self.client.get(reverse('alisveris_isaretle', args=[kalem.pk]))
        self.assertFalse(AlisverisKalemi.objects.get().alindi)
        yanit = self.client.post(reverse('alisveris_isaretle', args=[kalem.pk]))
        self.assertRedirects(yanit, reverse('alisveris_sayfasi'))
        self.assertTrue(AlisverisKalemi.objects.get().alindi)

    def test_sil(self):
        kalem = alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        self.client.post(reverse('alisveris_sil', args=[kalem.pk]))
        self.assertEqual(AlisverisKalemi.objects.count(), 0)

    def test_olmayan_kalem_404(self):
        self.assertEqual(self.client.post(reverse('alisveris_isaretle', args=[999])).status_code, 404)
        self.assertEqual(self.client.post(reverse('alisveris_sil', args=[999])).status_code, 404)

    def test_dolaba_ekle_basarili(self):
        kalem = alisveris_listesi.listeye_ekle(self.yumurta, 6, 'adet')
        alisveris_listesi.isaretle(kalem)
        yanit = self.client.post(reverse('alinanlari_dolaba_ekle'), follow=True)
        self.assertRedirects(yanit, reverse('stok_sayfasi'))
        self.assertContains(yanit, '1 ürün dolabına eklendi')
        self.assertEqual(StokKalemi.objects.get().miktar, 6)
        self.assertEqual(AlisverisKalemi.objects.count(), 0)

    def test_dolaba_ekle_isaretli_yoksa_mesaj(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        yanit = self.client.post(reverse('alinanlari_dolaba_ekle'), follow=True)
        self.assertContains(yanit, 'İşaretli ürün yok')
        self.assertEqual(StokKalemi.objects.count(), 0)

    def test_dolaba_ekle_hata_olursa_hicbir_sey_degismez(self):
        bal = Malzeme.objects.create(ad='bal', varsayilan_birim='gram')
        stok.stoga_ekle('un', 300, 'gram')
        AlisverisKalemi.objects.create(malzeme=bal, miktar=200, birim='gram', alindi=True)
        AlisverisKalemi.objects.create(malzeme=self.un, miktar=1, birim='adet', alindi=True)
        yanit = self.client.post(reverse('alinanlari_dolaba_ekle'), follow=True)
        self.assertContains(yanit, 'hiçbir şey değişmedi')
        self.assertFalse(StokKalemi.objects.filter(malzeme=bal).exists())
        self.assertEqual(AlisverisKalemi.objects.count(), 2)

    def test_dolaba_ekle_get_ile_calismaz(self):
        kalem = alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        alisveris_listesi.isaretle(kalem)
        self.client.get(reverse('alinanlari_dolaba_ekle'))
        self.assertEqual(StokKalemi.objects.count(), 0)


class TarifdenListeyeEklemeTesti(AlisverisListesiTestVerisi):
    """Tarif detayındaki "Eksikleri listeye ekle" düğmesi."""

    def test_eksik_varsa_dugme_gorunur(self):
        yanit = self.client.get(reverse('tarif_detay', args=[self.omlet.pk]) + '?kisi=3')
        self.assertContains(yanit, 'Eksikleri listeye ekle (3 kişilik)')

    def test_eksik_yoksa_dugme_yok(self):
        stok.stoga_ekle('yumurta', 10, 'adet')
        stok.stoga_ekle('un', 1000, 'gram')
        yanit = self.client.get(reverse('tarif_detay', args=[self.omlet.pk]))
        self.assertNotContains(yanit, 'Eksikleri listeye ekle')

    def test_secili_kisi_sayisina_gore_eklenir(self):
        yanit = self.client.post(reverse('eksikleri_listeye_ekle', args=[self.omlet.pk]), {'kisi': '4'}, follow=True)
        self.assertRedirects(yanit, reverse('alisveris_sayfasi'))
        self.assertContains(yanit, '2 eksik malzeme alışveriş listene eklendi')
        self.assertEqual(AlisverisKalemi.objects.get(malzeme=self.yumurta).miktar, 8)   # 4 kişi = 2 katı
        self.assertContains(yanit, '8 adet')

    def test_bozuk_kisi_sayisinda_tarifin_porsiyonu_kullanilir(self):
        self.client.post(reverse('eksikleri_listeye_ekle', args=[self.omlet.pk]), {'kisi': 'abc'})
        self.assertEqual(AlisverisKalemi.objects.get(malzeme=self.yumurta).miktar, 4)

    def test_eksik_yoksa_uyari_ve_bos_liste(self):
        stok.stoga_ekle('yumurta', 10, 'adet')
        stok.stoga_ekle('un', 1000, 'gram')
        yanit = self.client.post(reverse('eksikleri_listeye_ekle', args=[self.omlet.pk]), {'kisi': '2'}, follow=True)
        self.assertContains(yanit, 'Eksik malzeme yok')
        self.assertEqual(AlisverisKalemi.objects.count(), 0)

    def test_get_ile_calismaz(self):
        yanit = self.client.get(reverse('eksikleri_listeye_ekle', args=[self.omlet.pk]))
        self.assertRedirects(yanit, reverse('tarif_detay', args=[self.omlet.pk]))
        self.assertEqual(AlisverisKalemi.objects.count(), 0)

    def test_gramaji_bilinmeyen_tarifte_cokmez(self):
        # tarifte "tuz" adetle yazılmış ama 1 adetinin gramı yok: eksik hesaplanamaz
        tuz = Malzeme.objects.create(ad='tuz', varsayilan_birim='gram', adet_gram=0)
        TarifMalzemesi.objects.create(tarif=self.omlet, malzeme=tuz, miktar=1, birim='adet')
        yanit = self.client.post(reverse('eksikleri_listeye_ekle', args=[self.omlet.pk]), {'kisi': '2'}, follow=True)
        self.assertContains(yanit, 'Listeye eklenemedi')
        self.assertEqual(AlisverisKalemi.objects.count(), 0)


class AnaSayfaListeTesti(AlisverisListesiTestVerisi):
    """Ana sayfadaki "Listeye ekle" düğmesi ve "listede X ürün" kartı."""

    def test_kart_listedeki_urun_sayisini_gosterir(self):
        alisveris_listesi.listeye_ekle(self.yumurta, 1, 'adet')
        alisveris_listesi.listeye_ekle(self.un, 1, 'gram')
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertEqual(yanit.context['ozet']['listedeki_sayisi'], 2)
        self.assertContains(yanit, 'ürün alışveriş listende')
        self.assertContains(yanit, f'href="{reverse("alisveris_sayfasi")}"')

    def test_oneri_varsa_listeye_ekle_dugmesi_gorunur(self):
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertContains(yanit, reverse('akilli_oneriyi_listeye_ekle'))

    def test_oneri_yoksa_dugme_yok(self):
        stok.stoga_ekle('yumurta', 10, 'adet')
        stok.stoga_ekle('un', 1000, 'gram')
        yanit = self.client.get(reverse('ana_sayfa'))
        self.assertNotContains(yanit, reverse('akilli_oneriyi_listeye_ekle'))

    def test_dugme_onerilen_malzemeleri_listeye_ekler(self):
        # Hiçbir şey yok: Omlet için 4 adet yumurta + 100 g un önerilir
        yanit = self.client.post(reverse('akilli_oneriyi_listeye_ekle'), follow=True)
        self.assertRedirects(yanit, reverse('alisveris_sayfasi'))
        self.assertContains(yanit, '2 ürün alışveriş listene eklendi')
        self.assertEqual(AlisverisKalemi.objects.get(malzeme=self.yumurta).miktar, 4)
        self.assertEqual(AlisverisKalemi.objects.get(malzeme=self.un).miktar, 100)

    def test_oneri_yokken_post_uyari_verir(self):
        stok.stoga_ekle('yumurta', 10, 'adet')
        stok.stoga_ekle('un', 1000, 'gram')
        yanit = self.client.post(reverse('akilli_oneriyi_listeye_ekle'), follow=True)
        self.assertContains(yanit, 'eklenecek bir öneri yok')
        self.assertEqual(AlisverisKalemi.objects.count(), 0)

    def test_get_ile_calismaz(self):
        yanit = self.client.get(reverse('akilli_oneriyi_listeye_ekle'))
        self.assertRedirects(yanit, reverse('ana_sayfa'))
        self.assertEqual(AlisverisKalemi.objects.count(), 0)


# ---------- Emojisiz arayüz: çizgi ikonlar ve malzeme görselleri ----------
class GorselTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_gorsel_dosya_adi(self):
        self.assertEqual(gorsel.gorsel_dosya_adi('Cut of meat'), 'cut-of-meat.png')
        self.assertEqual(gorsel.fluent_adresi('Cut of meat'),
                         'https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/Cut of meat/3D/cut_of_meat_3d.png')

    def test_kategori_bulma(self):
        self.assertEqual(gorsel.kategori_bul('domates'), 'sebze')
        self.assertEqual(gorsel.kategori_bul('Beyaz Peynir'), 'sut')
        self.assertEqual(gorsel.kategori_bul('tavuk but'), 'et')
        self.assertEqual(gorsel.kategori_bul('yumurta'), 'yumurta')
        self.assertEqual(gorsel.kategori_bul('bilinmeyen şey'), 'diger')

    def test_eslesen_ve_kategori_gorseli(self):
        self.assertEqual(gorsel.fluent_adi_bul('domates'), 'Tomato')
        self.assertEqual(gorsel.fluent_adi_bul('Kaşar Peyniri'), 'Cheese wedge')
        self.assertEqual(gorsel.fluent_adi_bul('pancar'), 'Leafy green')     # Fluent'te yok: kategori görseli
        self.assertEqual(gorsel.fluent_adi_bul('un'), 'Sheaf of rice')
        self.assertEqual(gorsel.fluent_adi_bul('su'), 'Droplet')
        self.assertEqual(gorsel.fluent_adi_bul('bilinmeyen şey'), 'Jar')
        self.assertEqual(gorsel.fluent_adi_bul('kırmızı soğan'), 'Onion')

    def test_domuz_urunu_gorseli_yok(self):
        for ad, (kategori, fluent_adi) in gorsel.MALZEMELER.items():
            self.assertNotEqual(fluent_adi, 'Bacon', ad)
        self.assertEqual(gorsel.fluent_adi_bul('sucuk'), 'Cut of meat')
        self.assertEqual(gorsel.fluent_adi_bul('pastırma'), 'Cut of meat')

    def test_yumurtanin_gorseli_yumurta(self):
        self.assertEqual(gorsel.fluent_adi_bul('yumurta'), 'Egg')
        self.assertEqual(gorsel.KATEGORI_IKONLARI['yumurta'], 'egg')   # yedek ikon şişe (süt) değil

    def test_gorsel_dosyasi_varsa_yol_doner(self):
        with tempfile.TemporaryDirectory() as gecici:
            klasor = Path(gecici) / 'dolap' / 'static' / 'dolap' / 'malzemeler'
            klasor.mkdir(parents=True)
            (klasor / 'tomato.png').write_bytes(b'\x89PNG')
            with self.settings(BASE_DIR=gecici):
                self.assertEqual(gorsel.malzeme_gorseli('Domates')['yol'], 'dolap/malzemeler/tomato.png')
                self.assertEqual(gorsel.malzeme_gorseli('elma')['yol'], '')
                self.assertEqual(gorsel.malzeme_gorseli('elma')['ikon'], 'apple')

    def test_her_malzemenin_gorseli_tanimli(self):
        for malzeme in Malzeme.objects.all():
            self.assertIn(malzeme.ad, gorsel.MALZEMELER, malzeme.ad)

    def test_indirilen_dosyalar_tam_olarak_kullanilanlar(self):
        klasor = Path(__file__).resolve().parent / 'static' / 'dolap' / 'malzemeler'
        beklenen = {gorsel.gorsel_dosya_adi(ad) for ad in gorsel.kullanilan_gorseller()}
        var = {dosya.name for dosya in klasor.iterdir() if dosya.name != 'LICENSE'}
        self.assertEqual(var, beklenen)
        self.assertTrue((klasor / 'LICENSE').exists())

    def test_gorseller_128_piksel(self):
        klasor = Path(__file__).resolve().parent / 'static' / 'dolap' / 'malzemeler'
        for dosya in klasor.glob('*.png'):
            resim = cv2.imread(str(dosya), cv2.IMREAD_UNCHANGED)
            self.assertEqual(resim.shape[:2], (128, 128), dosya.name)

    def test_ikon_dosyalari_ve_lisans_var(self):
        klasor = Path(__file__).resolve().parent / 'static' / 'dolap' / 'ikonlar'
        css = (Path(__file__).resolve().parent / 'static' / 'dolap' / 'style.css').read_text(encoding='utf-8')
        for ad in set(gorsel.KATEGORI_IKONLARI.values()):
            self.assertTrue((klasor / (ad + '.svg')).exists(), ad)
            self.assertIn('.ikon-' + ad, css)
        self.assertTrue((klasor / 'LICENSE').exists())


class EmojisizArayuzTesti(TestCase):
    fixtures = ['malzemeler', 'demo']

    def test_sayfalarda_emoji_yok(self):
        emojiler = ['🍅', '🛒', '📷', '📊', '🧺', '🔥', '✅', '📝', '📱', '✨', '🍳', '☑', '☐', '✕', '✓', '✗']
        stok.stoga_ekle('domates', 2, 'adet')
        stok.stoga_ekle('yumurta', 3, 'adet')
        tarif = Tarif.objects.first()
        adresler = [reverse('ana_sayfa'), reverse('stok_sayfasi'), reverse('tarifler_sayfasi'),
                    reverse('tarif_detay', args=[tarif.pk]), reverse('alisveris_sayfasi'),
                    reverse('istatistik_sayfasi'), reverse('fotograftan_ekle')]
        for adres in adresler:
            html = self.client.get(adres).content.decode()
            for isaret in emojiler:
                self.assertNotIn(isaret, html, f'{adres} içinde {isaret}')

    def test_menude_ikonlar_var(self):
        html = self.client.get(reverse('ana_sayfa')).content.decode()
        for ad in ['house', 'refrigerator', 'chef-hat', 'camera', 'shopping-cart', 'chart-column']:
            self.assertIn('ikon-' + ad, html)
