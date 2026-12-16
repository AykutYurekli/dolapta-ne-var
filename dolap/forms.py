# Formlar: stoğa elle ekleme, düzenleme, fotoğraf yükleme, fotoğraftan gelen tahminleri onaylama
# ve tarif arama (arama kutusu + kategori).
from django import forms

from .models import BIRIM_SECENEKLERI, KATEGORI_SECENEKLERI


class StokEkleForm(forms.Form):
    """Malzeme adı, miktar ve birim alır."""
    ad = forms.CharField(label='Malzeme adı', max_length=100)
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)


class FotografForm(forms.Form):
    """Tezgâh fotoğrafı yükleme formu.

    accept="image/*": sadece resim seçilebilir.
    capture="environment": telefonda düğmeye basınca arka kamera açılır (bilgisayarda etkisi yok).
    """
    fotograf = forms.FileField(
        label='Fotoğraf',
        widget=forms.FileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
    )


class OnaySatiriForm(forms.Form):
    """Tanınan malzemeler tablosunun bir satırı. Ad boşsa veya "Ekle" işaretsizse satır yok sayılır."""
    ad = forms.CharField(label='Malzeme', max_length=100, required=False)
    miktar = forms.FloatField(label='Miktar', min_value=0.01, required=False)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)
    ekle = forms.BooleanField(label='Ekle', required=False, initial=True)   # varsayılan: işaretli

    def clean(self):
        """Adı yazılı ve eklenecek satırda miktar zorunludur."""
        veri = super().clean()
        if veri.get('ad') and veri.get('ekle') and veri.get('miktar') is None:
            self.add_error('miktar', 'Miktar gir.')
        return veri


# Onay tablosu: tanınan satırlar + kullanıcının doldurabileceği 3 boş satır
OnayFormSeti = forms.formset_factory(OnaySatiriForm, extra=3)


class TarifAramaForm(forms.Form):
    """Tarifler sayfasındaki arama kutusu ve kategori seçimi (ikisi de boş bırakılabilir)."""
    ara = forms.CharField(
        label='Ara', max_length=100, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Tarif ya da malzeme ara (örn. yumurta)', 'type': 'search'}),
    )
    kategori = forms.ChoiceField(
        label='Kategori', required=False,
        choices=[('', 'Tüm kategoriler')] + KATEGORI_SECENEKLERI,
    )


class StokDuzenleForm(forms.Form):
    """Miktar, birim ve malzemenin dönüşüm/kalori bilgisi düzeltilebilir."""
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)
    adet_gram = forms.FloatField(label='1 adet kaç gram? (bilinmiyorsa 0)', min_value=0)
    kalori_100g = forms.FloatField(label='100 g kaç kcal? (bilinmiyorsa 0)', min_value=0)
