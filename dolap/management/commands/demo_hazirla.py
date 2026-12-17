# Sunumdan önce demo verisini hazırlar: python manage.py demo_hazirla
# 1. Stoktaki bütün kalemleri siler. (Yoksa "loaddata demo", sonradan eklenen kalemlerle çakışıp hata verir
#    ve demoda olmayan malzemeler stokta kalırdı.)
# 2. demo.json'u yükler: 31 tarif ve 8 kalemlik demo stoğu.
# 3. Örnek yemek geçmişini yükler ve tarihleri bugüne kaydırır (gecmis_yukle komutu).
# Malzeme listesi, yapay zekâdan kaydedilen tarifler ve gerçek yemek kayıtları silinmez.
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from ...models import StokKalemi


class Command(BaseCommand):
    help = 'Stoğu temizler, demo verisini ve örnek yemek geçmişini yükler.'

    def handle(self, *args, **options):
        """Stoğu siler ve demo verisini yükler; bir adım hata verirse stok eski hâlinde kalır."""
        with transaction.atomic():
            silinen = StokKalemi.objects.count()
            StokKalemi.objects.all().delete()
            call_command('loaddata', 'demo', verbosity=0)
        self.stdout.write(f'Stok temizlendi ({silinen} kalem), demo verisi yüklendi: '
                          f'{StokKalemi.objects.count()} stok kalemi.')
        call_command('gecmis_yukle', stdout=self.stdout)
