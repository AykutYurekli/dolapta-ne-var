# Sunum için örnek yemek geçmişini yükler: python manage.py gecmis_yukle
# gecmis.json dosyasını yükler ve tarihleri bugüne kaydırır (grafik "son 14 gün"ü gösterdiği için).
from django.core.management import call_command
from django.core.management.base import BaseCommand

from ...moduller import gecmis


class Command(BaseCommand):
    help = 'Örnek yemek geçmişini (gecmis.json) yükler ve tarihleri bugüne kaydırır.'

    def handle(self, *args, **options):
        """Fixture'ı yükler, sonra tarihleri kaydırır."""
        call_command('loaddata', 'gecmis', verbosity=0)
        sayi = gecmis.demo_tarihlerini_bugune_tasi()
        self.stdout.write(f'{sayi} örnek kayıt yüklendi; en yenisi bugünün tarihiyle.')
