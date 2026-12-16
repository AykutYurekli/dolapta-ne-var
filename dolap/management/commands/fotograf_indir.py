# Yönetim komutu: tarifler için Vikipedi'den fotoğraf indirir (internet gerekir; site ise internetsiz çalışır).
# Kullanım:
#   python manage.py fotograf_indir                    -> sadece fotoğrafı olmayan tarifler
#   python manage.py fotograf_indir --tarif "Kısır"    -> sadece bu tarif (fotoğrafı olsa da yeniden)
#   python manage.py fotograf_indir --hepsi            -> bütün tarifler yeniden
# Her fotoğraf bulunduğu anda kaydedilir. İnternet yarıda kesilirse o ana kadar kaydedilenler kalır;
# komut tekrar çalıştırılınca kalan tariflerden devam eder. Kaynak listesi her çalıştırmada veritabanından yeniden yazılır.
import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from dolap.models import Tarif
from dolap.moduller import vikipedi

HEDEF_KLASOR = settings.BASE_DIR / 'dolap' / 'static' / 'dolap' / 'tarifler'
STATIC_YOLU = 'dolap/tarifler/'     # {% static %} etiketinde kullanılan yol
KAYNAK_DOSYASI = settings.BASE_DIR / 'docs' / 'fotograf_kaynaklari.md'


def fotografi_kaydet(tarif, bulunan):
    """Bulunan fotoğrafı klasöre yazar ve tarifin fotoğraf alanlarını doldurur. bulunan None ise alanları boşaltır."""
    if bulunan is None:
        # Eski bir fotoğraf varsa dosyasını da sil (yanlış fotoğraf projede kalmasın)
        if tarif.fotograf != '':
            eski_dosya = HEDEF_KLASOR / tarif.fotograf.rsplit('/', 1)[-1]
            if eski_dosya.exists():
                eski_dosya.unlink()
        tarif.fotograf = ''
        tarif.fotograf_yazar = ''
        tarif.fotograf_lisans = ''
        tarif.fotograf_kaynak = ''
    else:
        HEDEF_KLASOR.mkdir(parents=True, exist_ok=True)
        dosya_adi = vikipedi.dosya_adi_yap(tarif.ad)
        (HEDEF_KLASOR / dosya_adi).write_bytes(bulunan['jpeg'])
        tarif.fotograf = STATIC_YOLU + dosya_adi
        tarif.fotograf_yazar = bulunan['yazar']
        tarif.fotograf_lisans = bulunan['lisans']
        tarif.fotograf_kaynak = bulunan['dosya_sayfasi']
    tarif.save()


def kaynaklari_yaz():
    """docs/fotograf_kaynaklari.md dosyasını veritabanındaki tüm tariflerden yeniden yazar."""
    KAYNAK_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
    icerik = vikipedi.kaynak_tablosu(Tarif.objects.order_by('ad'), datetime.date.today().isoformat())
    KAYNAK_DOSYASI.write_text(icerik, encoding='utf-8')


class Command(BaseCommand):
    help = 'Tarifler için Türkçe (bulunamazsa İngilizce) Vikipedi\'den fotoğraf indirir.'

    def add_arguments(self, parser):
        """Komut seçenekleri: --hepsi ve --tarif."""
        parser.add_argument('--hepsi', action='store_true',
                            help='Fotoğrafı olan tarifleri de yeniden indir.')
        parser.add_argument('--tarif', action='append', default=[],
                            help='Sadece bu tarifi işle (birden fazla kez yazılabilir).')

    def handle(self, *args, **options):
        """Seçilen tarifler için fotoğrafı bulur, kaydeder ve kaynak listesini yazar."""
        if options['tarif']:
            tarifler = list(Tarif.objects.filter(ad__in=options['tarif']).order_by('ad'))
            if len(tarifler) != len(options['tarif']):
                raise CommandError('Bu adla tarif bulunamadı. Tarif adını tam yaz, örn. --tarif "Kısır"')
        elif options['hepsi']:
            tarifler = list(Tarif.objects.order_by('ad'))
        else:
            tarifler = list(Tarif.objects.filter(fotograf='').order_by('ad'))

        if len(tarifler) == 0:
            self.stdout.write('Fotoğrafı eksik tarif yok. Hepsini yeniden indirmek için: --hepsi')
            return

        self.stdout.write(f'{len(tarifler)} tarif için Vikipedi\'de fotoğraf aranıyor (istekler arası {vikipedi.istek_araligi()} sn beklenir)...')

        kaydedilen = 0
        for tarif in tarifler:
            try:
                bulunan = vikipedi.tarif_fotografini_bul(tarif.ad)
            except vikipedi.BaglantiHatasi as hata:
                kaynaklari_yaz()
                raise CommandError(f'{hata} {kaydedilen} tarifin fotoğrafı kaydedildi; '
                                   f'kalanlar için komutu tekrar çalıştır.')

            fotografi_kaydet(tarif, bulunan)
            if bulunan is not None:
                kaydedilen = kaydedilen + 1
                self.stdout.write(f'  [tamam] {tarif.ad}: {bulunan["site"]}.wikipedia "{bulunan["sayfa"]}" ({bulunan["lisans"]})')
            elif tarif.ad in vikipedi.UYGUN_FOTOGRAF_YOK:
                self.stdout.write(f'  [atla]  {tarif.ad}: uygun fotoğraf yok listesinde, emoji kalır.')
            else:
                self.stdout.write(f'  [yok]   {tarif.ad}: fotoğraf bulunamadı, emoji gösterilecek.')

        kaynaklari_yaz()
        self.stdout.write(f'Bitti: {kaydedilen}/{len(tarifler)} tarifin fotoğrafı kaydedildi.')
        self.stdout.write('Kaynaklar: docs/fotograf_kaynaklari.md')
