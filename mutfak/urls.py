# Proje seviyesindeki adresler: yönetim paneli ve dolap uygulamasının adresleri.
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('dolap.urls')),
]
