# Yönetim paneline modelleri kaydeder.
from django.contrib import admin

from .models import Malzeme, StokKalemi

admin.site.register(Malzeme)
admin.site.register(StokKalemi)
