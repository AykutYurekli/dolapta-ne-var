# dolap uygulamasının adresleri.
from django.urls import path

from . import views

urlpatterns = [
    path('', views.ana_sayfa, name='ana_sayfa'),
    path('istatistik/', views.istatistik_sayfasi, name='istatistik_sayfasi'),
    path('stok/', views.stok_sayfasi, name='stok_sayfasi'),
    path('stok/ekle/', views.stok_ekle, name='stok_ekle'),
    path('stok/<int:pk>/duzenle/', views.stok_duzenle, name='stok_duzenle'),
    path('stok/<int:pk>/sil/', views.stok_sil, name='stok_sil'),
    path('fotograf/', views.fotograftan_ekle, name='fotograftan_ekle'),
    path('fotograf/onayla/', views.fotograf_onayla, name='fotograf_onayla'),
    path('tarifler/', views.tarifler_sayfasi, name='tarifler_sayfasi'),
    path('tarifler/<int:pk>/', views.tarif_detay, name='tarif_detay'),
    path('tarifler/yapay-zeka/', views.tarif_onerileri, name='tarif_onerileri'),
    path('tarifler/yapay-zeka/<int:sira>/kaydet/', views.tarif_onerisini_kaydet, name='tarif_onerisini_kaydet'),
    path('tarifler/<int:pk>/yaptim/', views.yemegi_yaptim, name='yemegi_yaptim'),
    path('tarifler/<int:pk>/eksikleri-ekle/', views.eksikleri_listeye_ekle, name='eksikleri_listeye_ekle'),
    path('alisveris/', views.alisveris_sayfasi, name='alisveris_sayfasi'),
    path('alisveris/oneriyi-ekle/', views.akilli_oneriyi_listeye_ekle, name='akilli_oneriyi_listeye_ekle'),
    path('alisveris/dolaba-ekle/', views.alinanlari_dolaba_ekle, name='alinanlari_dolaba_ekle'),
    path('alisveris/<int:pk>/isaretle/', views.alisveris_isaretle, name='alisveris_isaretle'),
    path('alisveris/<int:pk>/sil/', views.alisveris_sil, name='alisveris_sil'),
]
