# Yönetim paneline modelleri kaydeder.
# Tarif sayfasında malzemeleri aynı ekranda satır satır girmek için "inline" kullanılır.
from django.contrib import admin

from .models import AlisverisKalemi, Malzeme, StokKalemi, Tarif, TarifMalzemesi, YemekGecmisi


class TarifMalzemesiSatiri(admin.TabularInline):
    """Tarif düzenleme ekranında malzeme satırları."""
    model = TarifMalzemesi
    extra = 1


class TarifYonetimi(admin.ModelAdmin):
    """Tarif ekranına malzeme satırlarını ekler."""
    inlines = [TarifMalzemesiSatiri]


admin.site.register(Malzeme)
admin.site.register(StokKalemi)
admin.site.register(Tarif, TarifYonetimi)
admin.site.register(YemekGecmisi)
admin.site.register(AlisverisKalemi)
