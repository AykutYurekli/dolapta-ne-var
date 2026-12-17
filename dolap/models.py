# Veri modelleri: Malzeme (ne olduğu), StokKalemi (elimizde ne kadar var),
# Tarif ve TarifMalzemesi (bir yemek için hangi malzemeden ne kadar gerekir), YemekGecmisi (yapılan yemekler),
# AlisverisKalemi (alışveriş listesindeki ürün).
# ad_duzenle / ad_gorunumu: malzeme adını kaydederken küçük harfe, gösterirken baş harfi büyüğe çevirir.
from django.db import models
from django.utils import timezone

BIRIM_SECENEKLERI = [
    ('adet', 'adet'),
    ('gram', 'gram'),
]


def ad_duzenle(ad):
    """Malzeme adını küçük harfe çevirir ve baştaki/sondaki boşlukları siler (Türkçe I/İ'ye dikkat)."""
    ad = ad.strip()
    ad = ad.replace('İ', 'i').replace('I', 'ı')
    return ad.lower()


def ad_gorunumu(ad):
    """Ekranda göstermek için ilk harfi büyütür (domates -> Domates, ışık -> Işık)."""
    if ad == '':
        return ad
    ilk = ad[0]
    if ilk == 'i':
        ilk = 'İ'
    elif ilk == 'ı':
        ilk = 'I'
    else:
        ilk = ilk.upper()
    return ilk + ad[1:]


class MalzemeYoneticisi(models.Manager):
    """Fixture dosyalarında malzeme numarayla değil adıyla gösterilebilsin diye."""

    def get_by_natural_key(self, ad):
        return self.get(ad=ad)


class Malzeme(models.Model):
    """Bir yiyecek malzemesi: adı, varsayılan birimi, 1 adetin gramı ve 100 g kalorisi."""
    ad = models.CharField(max_length=100, unique=True)
    varsayilan_birim = models.CharField(max_length=10, choices=BIRIM_SECENEKLERI, default='adet')
    adet_gram = models.FloatField(default=0)      # 1 adetin ortalama gramı (örn. yumurta 50)
    kalori_100g = models.FloatField(default=0)    # 100 g başına kcal

    objects = MalzemeYoneticisi()

    def natural_key(self):
        """Fixture'da malzemeyi tanımlayan bilgi: adı."""
        return (self.ad,)

    def save(self, *args, **kwargs):
        """Kaydetmeden önce adı küçük harfe çevirir."""
        self.ad = ad_duzenle(self.ad)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.ad


class StokKalemi(models.Model):
    """Stoktaki bir malzemenin miktarı. Malzeme başına tek kayıt vardır."""
    malzeme = models.OneToOneField(Malzeme, on_delete=models.CASCADE)
    miktar = models.FloatField()
    birim = models.CharField(max_length=10, choices=BIRIM_SECENEKLERI)

    def __str__(self):
        return f'{self.malzeme.ad}: {self.miktar} {self.birim}'


KATEGORI_SECENEKLERI = [
    ('kahvalti', 'Kahvaltılık'),
    ('corba', 'Çorba'),
    ('ana_yemek', 'Ana yemek'),
    ('zeytinyagli', 'Zeytinyağlı'),
    ('pilav_makarna', 'Pilav ve makarna'),
    ('salata', 'Salata'),
    ('tatli', 'Tatlı'),
]


class TarifYoneticisi(models.Manager):
    """Fixture dosyalarında tarif numarayla değil adıyla gösterilebilsin diye."""

    def get_by_natural_key(self, ad):
        return self.get(ad=ad)


class Tarif(models.Model):
    """Bir yemek tarifi: adı, kategorisi, kısa açıklaması, yapılışı, kaç kişilik olduğu ve (varsa) fotoğrafı."""
    ad = models.CharField(max_length=100, unique=True)
    kategori = models.CharField(max_length=20, choices=KATEGORI_SECENEKLERI, default='ana_yemek')
    aciklama = models.CharField(max_length=200, blank=True)
    yapilis = models.TextField()
    porsiyon = models.PositiveSmallIntegerField(default=2)   # malzeme miktarları kaç kişilik

    # static klasöründeki fotoğrafın yolu, örn. "dolap/tarifler/menemen.jpg". Boşsa emoji gösterilir.
    # python manage.py fotograf_indir komutu doldurur; yazar, lisans ve kaynak da onunla birlikte yazılır.
    fotograf = models.CharField(max_length=200, blank=True, default='')
    fotograf_yazar = models.CharField(max_length=200, blank=True, default='')
    fotograf_lisans = models.CharField(max_length=100, blank=True, default='')
    fotograf_kaynak = models.URLField(max_length=500, blank=True, default='')   # Vikipedi/Commons dosya sayfası

    objects = TarifYoneticisi()

    def __str__(self):
        return self.ad


class TarifMalzemesi(models.Model):
    """Bir tarifte kullanılan malzeme ve miktarı (örn. Menemen: 2 adet yumurta)."""
    tarif = models.ForeignKey(Tarif, on_delete=models.CASCADE, related_name='malzemeler')
    malzeme = models.ForeignKey(Malzeme, on_delete=models.CASCADE)
    miktar = models.FloatField()
    birim = models.CharField(max_length=10, choices=BIRIM_SECENEKLERI)

    def __str__(self):
        return f'{self.tarif.ad}: {self.miktar} {self.birim} {self.malzeme.ad}'


class AlisverisKalemi(models.Model):
    """Alışveriş listesindeki bir ürün. Malzeme başına tek satır vardır; alındı=True ise "sepete atıldı"."""
    malzeme = models.OneToOneField(Malzeme, on_delete=models.CASCADE)
    miktar = models.FloatField()
    birim = models.CharField(max_length=10, choices=BIRIM_SECENEKLERI)
    alindi = models.BooleanField(default=False)
    eklenme_tarihi = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = 'alışveriş kalemi'
        verbose_name_plural = 'alışveriş listesi'

    def __str__(self):
        return f'{self.malzeme.ad}: {self.miktar} {self.birim}'


class YemekGecmisi(models.Model):
    """"Yemeği yaptım" denilen her yemeğin kaydı: ne zaman, hangi tarif, toplam kaç kcal."""
    tarih = models.DateTimeField(default=timezone.now)
    tarif = models.ForeignKey(Tarif, on_delete=models.CASCADE)
    toplam_kalori = models.IntegerField(default=0)   # pişirilen yemeğin tamamının tahmini kcal değeri

    class Meta:
        verbose_name = 'yemek kaydı'            # admin panelinde görünen ad
        verbose_name_plural = 'yemek geçmişi'

    def __str__(self):
        return f'{timezone.localtime(self.tarih):%d.%m.%Y} {self.tarif.ad}'
