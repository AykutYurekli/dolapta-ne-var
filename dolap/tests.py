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
from .models import ad_gorunumu
from .moduller import kalori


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
from .models import Tarif, TarifMalzemesi
from .moduller import tarif_eslestirme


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
