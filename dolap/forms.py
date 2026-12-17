# Formlar: stoğa elle ekleme, düzenleme, fotoğraf yükleme, fotoğraftan gelen tahminleri onaylama
# tarif arama (arama kutusu + kategori) ve alışveriş listesine ürün ekleme.
from django import forms

from .models import BIRIM_SECENEKLERI, KATEGORI_SECENEKLERI, Malzeme, ad_gorunumu
from .moduller import malzeme_listesi

# Malzeme adı kutusu: yazdıkça listeden öneri çıkar (şablondaki datalist)
MALZEME_KUTUSU = {'list': 'malzeme-listesi', 'autocomplete': 'off'}


def listedeki_malzeme(ad):
    """Adı listede bulur; yoksa form hatası verir."""
    malzeme = malzeme_listesi.malzeme_bul(ad)
    if malzeme is None:
        raise forms.ValidationError(malzeme_listesi.listede_yok_mesaji(ad))
    return malzeme


class StokEkleForm(forms.Form):
    """Malzeme adı, miktar ve birim alır."""
    ad = forms.CharField(label='Malzeme adı', max_length=100, widget=forms.TextInput(attrs=MALZEME_KUTUSU))
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)

    def clean_ad(self):
        """Listede olmayan ad kabul edilmez."""
        listedeki_malzeme(self.cleaned_data['ad'])
        return self.cleaned_data['ad']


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
    ad = forms.CharField(label='Malzeme', max_length=100, required=False,
                         widget=forms.TextInput(attrs=MALZEME_KUTUSU))
    miktar = forms.FloatField(label='Miktar', min_value=0.01, required=False)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)
    ekle = forms.BooleanField(label='Ekle', required=False, initial=True)   # varsayılan: işaretli

    def listede_yok(self):
        """Satırda ad yazılı ama listede yoksa True (satır kırmızı gösterilir)."""
        ad = (self['ad'].value() or '').strip()
        return ad != '' and malzeme_listesi.malzeme_bul(ad) is None

    def clean(self):
        """Adı yazılı ve eklenecek satırda miktar zorunludur."""
        veri = super().clean()
        if veri.get('ad') and veri.get('ekle') and veri.get('miktar') is None:
            self.add_error('miktar', 'Miktar gir.')
        # İşaretli satırdaki ad listede olmalı (işaretsiz satır zaten eklenmez)
        if veri.get('ad') and veri.get('ekle') and malzeme_listesi.malzeme_bul(veri['ad']) is None:
            self.add_error('ad', malzeme_listesi.listede_yok_mesaji(veri['ad']))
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
    """Malzeme, miktar, birim ve malzemenin dönüşüm/kalori bilgisi düzeltilebilir."""
    ad = forms.CharField(label='Malzeme adı', max_length=100, widget=forms.TextInput(attrs=MALZEME_KUTUSU))
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)
    adet_gram = forms.FloatField(label='1 adet kaç gram? (bilinmiyorsa 0)', min_value=0)
    kalori_100g = forms.FloatField(label='100 g kaç kcal? (bilinmiyorsa 0)', min_value=0)

    def clean_ad(self):
        """Adı Malzeme kaydına çevirir; listede yoksa hata."""
        return listedeki_malzeme(self.cleaned_data['ad'])


class MalzemeSecici(forms.ModelChoiceField):
    """Açılır listede malzemeleri büyük harfle başlayan adıyla gösterir (domates -> Domates)."""

    def label_from_instance(self, malzeme):
        return ad_gorunumu(malzeme.ad)


class AlisverisEkleForm(forms.Form):
    """Alışveriş listesine ekleme: malzeme listesinden seç, miktar ve birim gir."""
    malzeme = MalzemeSecici(label='Malzeme', queryset=Malzeme.objects.order_by('ad'), empty_label='Malzeme seç...')
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)
