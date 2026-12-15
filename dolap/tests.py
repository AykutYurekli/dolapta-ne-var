# Testler: birimler.py ve stok.py (Faz 1). Çalıştırmak için: python manage.py test
from django.test import TestCase
from django.urls import reverse

from .models import Malzeme, StokKalemi
from .moduller import birimler, stok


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
        self.assertContains(yanit, 'soğan')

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
