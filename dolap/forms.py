# Formlar: stoğa elle ekleme ve düzenleme.
from django import forms

from .models import BIRIM_SECENEKLERI


class StokEkleForm(forms.Form):
    """Malzeme adı, miktar ve birim alır."""
    ad = forms.CharField(label='Malzeme adı', max_length=100)
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)


class StokDuzenleForm(forms.Form):
    """Sadece miktar ve birim değiştirilir."""
    miktar = forms.FloatField(label='Miktar', min_value=0.01)
    birim = forms.ChoiceField(label='Birim', choices=BIRIM_SECENEKLERI)
