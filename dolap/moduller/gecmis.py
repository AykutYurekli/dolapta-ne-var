# Yemek geçmişi: "Yemeği yaptım" denilen yemekleri kaydeder.
# Önemli fonksiyonlar: gecmise_kaydet (stok.tariften_dus çağırır), demo_tarihlerini_bugune_tasi (sunum için).
from django.utils import timezone

from ..models import YemekGecmisi
from . import kalori

# gecmis.json içindeki örnek kayıtların numaraları bu sayıdan başlar; gerçek kayıtlarla karışmaz
DEMO_ILK_NUMARA = 1001
DEMO_SON_NUMARA = 1999


def gecmise_kaydet(tarif):
    """Yapılan yemeği şu anki tarih ve toplam tahmini kalorisiyle kaydeder."""
    return YemekGecmisi.objects.create(tarif=tarif, toplam_kalori=kalori.tarif_kalorisi(tarif))


def demo_tarihlerini_bugune_tasi():
    """Örnek kayıtların tarihlerini, en yenisi bugüne gelecek şekilde hep birlikte kaydırır.

    Fixture'daki tarihler sabit olduğu için birkaç hafta sonra "son 14 gün" grafiği boş kalırdı.
    Gerçek kayıtlara dokunmaz. Döndürür: kaydırılan kayıt sayısı.
    """
    kayitlar = list(YemekGecmisi.objects.filter(pk__gte=DEMO_ILK_NUMARA, pk__lte=DEMO_SON_NUMARA))
    if len(kayitlar) == 0:
        return 0

    en_yeni = kayitlar[0].tarih
    for kayit in kayitlar:
        if kayit.tarih > en_yeni:
            en_yeni = kayit.tarih

    # Kaç gün kaydırılacak: saat aynı kalsın diye sadece gün farkı eklenir
    fark = timezone.localdate() - timezone.localdate(en_yeni)
    for kayit in kayitlar:
        kayit.tarih = kayit.tarih + fark
        kayit.save()
    return len(kayitlar)
