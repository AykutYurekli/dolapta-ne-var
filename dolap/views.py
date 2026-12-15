# Sayfa fonksiyonları: isteği alır, şablonu döndürür.
from django.shortcuts import render


def ana_sayfa(request):
    """Karşılama sayfasını gösterir."""
    return render(request, 'dolap/ana_sayfa.html')
