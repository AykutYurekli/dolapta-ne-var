# Formlar: stoğa elle ekleme ve düzenleme.
from django import forms

from .models import BIRIM_SECENEKLERI


class StokEkleForm(forms.Form):
    """Malzeme adı, miktar ve birim alır."""
    ad = forms.CharField(label='Malzeme adı', max_length=100)
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)


class StokDuzenleForm(forms.Form):
    """Miktar, birim ve malzemenin dönüşüm/kalori bilgisi düzeltilebilir."""
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)
    adet_gram = forms.FloatField(label='1 adet kaç gram? (bilinmiyorsa 0)', min_value=0)
    kalori_100g = forms.FloatField(label='100 g kaç kcal? (bilinmiyorsa 0)', min_value=0)
