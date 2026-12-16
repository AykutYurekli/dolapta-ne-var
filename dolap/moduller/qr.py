# Ana sayfadaki "Telefonunla aç" kartı: yerel ağ adresini ve onun QR kodunu (SVG) hazırlar.
# Önemli fonksiyon: telefon_karti. qrcode paketinin SVG çıktısı kullanılır, Pillow gerekmez.
import qrcode
import qrcode.image.svg

from ..management.commands.telefon_adresi import PORT, yerel_ip_bul


def qr_svg(metin):
    """Metni QR koda çevirir ve sayfaya gömülebilecek SVG yazısı olarak döndürür."""
    resim = qrcode.make(metin, image_factory=qrcode.image.svg.SvgPathImage, border=4)
    return resim.to_string(encoding='unicode')


def telefon_karti():
    """{'adres', 'svg'} sözlüğü döndürür. IP bulunamazsa None (kart gösterilmez)."""
    ip = yerel_ip_bul()
    if ip is None:
        return None
    adres = f'http://{ip}:{PORT}'
    return {'adres': adres, 'svg': qr_svg(adres)}
