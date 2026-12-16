# Yönetim komutu: bilgisayarın yerel ağ (Wi-Fi) IP adresini bulur ve
# telefonda açılacak adresi terminale yazar.
# Kullanım: python manage.py telefon_adresi
import socket

from django.core.management.base import BaseCommand

PORT = 8000


def yerel_ip_bul():
    """Bilgisayarın yerel ağdaki IP adresini (örn. 192.168.1.35) döndürür, bulamazsa None.

    UDP soketi dışarıdaki bir adrese "bağlanır" gibi yapılır; aslında hiçbir veri gönderilmez.
    Bu sırada işletim sistemi hangi ağ kartını kullanacağını seçer, biz de o kartın adresini okuruz.
    """
    soket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        soket.connect(('8.8.8.8', 80))
        return soket.getsockname()[0]
    except OSError:
        return None   # internete/ağa bağlı değil
    finally:
        soket.close()


class Command(BaseCommand):
    help = 'Telefondan açılacak adresi (http://IP:8000) terminale yazar.'

    def handle(self, *args, **options):
        """Komut çalışınca IP adresini bulup talimatları yazar."""
        ip = yerel_ip_bul()
        if ip is None:
            self.stdout.write('Yerel IP adresi bulunamadı. Bilgisayar Wi-Fi\'a bağlı mı?')
            self.stdout.write('Windows: ipconfig  |  Mac/Linux: ifconfig ile elle bakabilirsin.')
            return

        self.stdout.write(f'Telefondan aç: http://{ip}:{PORT}')
        self.stdout.write('')
        self.stdout.write(f'1. Sunucuyu şöyle başlat: python manage.py runserver 0.0.0.0:{PORT}')
        self.stdout.write('2. Telefon bilgisayarla aynı Wi-Fi ağında olsun.')
        self.stdout.write('3. Windows güvenlik duvarı sorarsa "Özel ağlar"a izin ver.')
