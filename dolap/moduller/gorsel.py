# Malzeme görselleri: Microsoft Fluent Emoji (3D) görselleri (MIT lisansı), static/dolap/malzemeler/ içinde 128x128 PNG.
# Önemli fonksiyonlar: malzeme_gorseli (ad -> görsel yolu + yedek ikon), kategori_bul, dosya_adi_yap, fluent_adi_bul.
# Eşleştirme MALZEMELER sözlüğündedir: malzeme -> (kategori, Fluent görselinin adı). Fluent adı None ise kategorinin
# görseli kullanılır (KATEGORI_GORSELLERI). Görseller `python manage.py malzeme_gorselleri_indir` komutuyla indirilir.
import os

from django.conf import settings

from ..models import ad_duzenle

# Fluent Emoji deposu ve dosya adı kuralı: assets/<Klasör adı>/3D/<klasör_adı_küçük_harf>_3d.png
FLUENT_ADRES = 'https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/{}/3D/{}_3d.png'
FLUENT_LISANS_ADRESI = 'https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/LICENSE'

# Kategori -> o kategorinin genel Fluent görseli (malzemeye özel görsel yoksa bu çıkar)
KATEGORI_GORSELLERI = {
    'sebze': 'Leafy green',
    'meyve': 'Red apple',
    'et': 'Cut of meat',
    'sut': 'Glass of milk',
    'yumurta': 'Egg',
    'tahil': 'Sheaf of rice',
    'diger': 'Jar',
}

# Görsel dosyası hiç yoksa (komut çalıştırılmamışsa) gösterilecek çizgi ikon (static/dolap/ikonlar/, Lucide)
KATEGORI_IKONLARI = {
    'sebze': 'carrot',
    'meyve': 'apple',
    'et': 'beef',
    'sut': 'milk',
    'yumurta': 'egg',
    'tahil': 'wheat',
    'diger': 'package',
}

# Türkçe ad -> (kategori, Fluent görselinin adı ya da None).
# Domuz ürünü çağrıştıran görsel (Bacon) bilerek kullanılmadı; sucuk, pastırma, salam "Cut of meat" alır.
# Fluent'te karşılığı olmayanlar (pancar, incir, un, bulgur...) kategori görselini kullanır.
MALZEMELER = {
    'soğan': ('sebze', 'Onion'),
    'domates': ('sebze', 'Tomato'),
    'yumurta': ('yumurta', 'Egg'),
    'biber': ('sebze', 'Bell pepper'),
    'patates': ('sebze', 'Potato'),
    'salatalık': ('sebze', 'Cucumber'),
    'peynir': ('sut', 'Cheese wedge'),
    'makarna': ('tahil', 'Spaghetti'),
    'pirinç': ('tahil', 'Cooked rice'),
    'un': ('tahil', None),
    'süt': ('sut', 'Glass of milk'),
    'tereyağı': ('sut', 'Butter'),
    'zeytinyağı': ('diger', 'Olive'),
    'sucuk': ('et', 'Cut of meat'),
    'yoğurt': ('sut', 'Bowl with spoon'),
    'sarımsak': ('sebze', 'Garlic'),
    'yufka': ('tahil', 'Flatbread'),
    'maydanoz': ('sebze', 'Herb'),
    'sıvı yağ': ('diger', 'Olive'),
    'kırmızı mercimek': ('tahil', 'Beans'),
    'bulgur': ('tahil', None),
    'domates salçası': ('diger', 'Canned food'),
    'kuru nane': ('diger', 'Herb'),
    'pul biber': ('diger', 'Hot pepper'),
    'patlıcan': ('sebze', 'Eggplant'),
    'kıyma': ('et', 'Cut of meat'),
    'kuru fasulye': ('tahil', 'Beans'),
    'nohut': ('tahil', 'Beans'),
    'tavuk göğsü': ('et', 'Poultry leg'),
    'taze fasulye': ('sebze', 'Pea pod'),
    'pırasa': ('sebze', None),
    'havuç': ('sebze', 'Carrot'),
    'asma yaprağı': ('sebze', 'Herb'),
    'şehriye': ('tahil', 'Spaghetti'),
    'limon': ('meyve', 'Lemon'),
    'taze soğan': ('sebze', 'Onion'),
    'ekmek': ('tahil', 'Bread'),
    'irmik': ('tahil', None),
    'şeker': ('diger', None),
    'bal kabağı': ('sebze', 'Roasted sweet potato'),
    'ceviz': ('diger', 'Chestnut'),
    'pirinç unu': ('tahil', None),
    'kabak': ('sebze', 'Cucumber'),
    'marul': ('sebze', 'Leafy green'),
    'ıspanak': ('sebze', 'Leafy green'),
    'lahana': ('sebze', 'Leafy green'),
    'karnabahar': ('sebze', 'Broccoli'),
    'brokoli': ('sebze', 'Broccoli'),
    'kereviz': ('sebze', 'Leafy green'),
    'pancar': ('sebze', None),
    'kırmızı turp': ('sebze', None),
    'mantar': ('sebze', 'Mushroom'),
    'mısır': ('sebze', 'Ear of corn'),
    'bezelye': ('sebze', 'Pea pod'),
    'bamya': ('sebze', 'Pea pod'),
    'enginar': ('sebze', None),
    'dereotu': ('sebze', 'Herb'),
    'roka': ('sebze', 'Leafy green'),
    'nane': ('sebze', 'Herb'),
    'kapya biber': ('sebze', 'Bell pepper'),
    'dolmalık biber': ('sebze', 'Bell pepper'),
    'sivri biber': ('sebze', 'Hot pepper'),
    'kırmızı soğan': ('sebze', 'Onion'),
    'arpacık soğan': ('sebze', 'Onion'),
    'elma': ('meyve', 'Red apple'),
    'armut': ('meyve', 'Pear'),
    'muz': ('meyve', 'Banana'),
    'portakal': ('meyve', 'Tangerine'),
    'mandalina': ('meyve', 'Tangerine'),
    'çilek': ('meyve', 'Strawberry'),
    'kiraz': ('meyve', 'Cherries'),
    'vişne': ('meyve', 'Cherries'),
    'kayısı': ('meyve', 'Peach'),
    'şeftali': ('meyve', 'Peach'),
    'erik': ('meyve', 'Blueberries'),
    'üzüm': ('meyve', 'Grapes'),
    'karpuz': ('meyve', 'Watermelon'),
    'kavun': ('meyve', 'Melon'),
    'incir': ('meyve', None),
    'nar': ('meyve', None),
    'ayva': ('meyve', 'Pear'),
    'kivi': ('meyve', 'Kiwi fruit'),
    'avokado': ('meyve', 'Avocado'),
    'kuru üzüm': ('meyve', 'Grapes'),
    'kuru kayısı': ('meyve', None),
    'kuru incir': ('meyve', None),
    'dana eti': ('et', 'Cut of meat'),
    'kuzu eti': ('et', 'Meat on bone'),
    'dana kıyma': ('et', 'Cut of meat'),
    'tavuk but': ('et', 'Poultry leg'),
    'köfte': ('et', 'Cut of meat'),
    'pastırma': ('et', 'Cut of meat'),
    'salam': ('et', 'Cut of meat'),
    'balık': ('et', 'Fish'),
    'somon': ('et', 'Fish'),
    'hamsi': ('et', 'Fish'),
    'ton balığı': ('et', 'Fish'),
    'ciğer': ('et', 'Cut of meat'),
    'beyaz peynir': ('sut', 'Cheese wedge'),
    'kaşar peyniri': ('sut', 'Cheese wedge'),
    'lor peyniri': ('sut', 'Cheese wedge'),
    'labne': ('sut', 'Bowl with spoon'),
    'kaymak': ('sut', 'Bowl with spoon'),
    'krema': ('sut', 'Glass of milk'),
    'ayran': ('sut', 'Glass of milk'),
    'süzme yoğurt': ('sut', 'Bowl with spoon'),
    'margarin': ('sut', 'Butter'),
    'yeşil mercimek': ('tahil', 'Beans'),
    'barbunya': ('tahil', 'Beans'),
    'börülce': ('tahil', 'Beans'),
    'yulaf': ('tahil', None),
    'arpa şehriye': ('tahil', 'Spaghetti'),
    'erişte': ('tahil', 'Spaghetti'),
    'kuskus': ('tahil', None),
    'nişasta': ('tahil', None),
    'mısır unu': ('tahil', None),
    'tuz': ('diger', 'Salt'),
    'karabiber': ('diger', 'Salt'),
    'kimyon': ('diger', 'Salt'),
    'kekik': ('diger', 'Herb'),
    'toz biber': ('diger', 'Hot pepper'),
    'sumak': ('diger', 'Salt'),
    'tarçın': ('diger', 'Salt'),
    'zerdeçal': ('diger', 'Salt'),
    'zencefil': ('diger', 'Ginger root'),
    'susam': ('diger', 'Salt'),
    'çörek otu': ('diger', 'Salt'),
    'vanilya': ('diger', 'Salt'),
    'kakao': ('diger', 'Chocolate bar'),
    'karbonat': ('diger', 'Salt'),
    'kabartma tozu': ('diger', 'Salt'),
    'biber salçası': ('diger', 'Canned food'),
    'ketçap': ('diger', 'Canned food'),
    'mayonez': ('diger', 'Jar'),
    'sirke': ('diger', 'Jar'),
    'nar ekşisi': ('diger', 'Jar'),
    'bal': ('diger', 'Honey pot'),
    'pekmez': ('diger', 'Honey pot'),
    'reçel': ('diger', 'Jar'),
    'tahin': ('diger', 'Jar'),
    'tahin helvası': ('diger', None),
    'çikolata': ('diger', 'Chocolate bar'),
    'pudra şekeri': ('diger', 'Jar'),
    'ayçiçek yağı': ('diger', 'Olive'),
    'zeytin': ('diger', 'Olive'),
    'fındık': ('diger', 'Peanuts'),
    'badem': ('diger', 'Peanuts'),
    'antep fıstığı': ('diger', 'Peanuts'),
    'lavaş': ('tahil', 'Flatbread'),
    'bazlama': ('tahil', 'Flatbread'),
    'pide': ('tahil', 'Flatbread'),
    'simit': ('tahil', 'Bagel'),
    'bisküvi': ('tahil', 'Cookie'),
    'su': ('diger', 'Droplet'),
    'turşu': ('sebze', 'Cucumber'),
}


def gorsel_dosya_adi(fluent_adi):
    """Fluent görselinin yerel dosya adı: 'Cut of meat' -> 'cut-of-meat.png'."""
    return fluent_adi.lower().replace(' ', '-') + '.png'


def fluent_adresi(fluent_adi):
    """Fluent görselinin indirme adresi: 'Cut of meat' -> .../assets/Cut of meat/3D/cut_of_meat_3d.png"""
    return FLUENT_ADRES.format(fluent_adi, fluent_adi.lower().replace(' ', '_'))


def kullanilan_gorseller():
    """Kullanılan bütün Fluent görsel adlarını (malzemeler + kategoriler) sıralı liste olarak döndürür."""
    adlar = set(KATEGORI_GORSELLERI.values())
    for kategori, fluent_adi in MALZEMELER.values():
        if fluent_adi is not None:
            adlar.add(fluent_adi)
    return sorted(adlar)


def malzeme_kaydi_bul(malzeme_adi):
    """Malzemenin MALZEMELER kaydını döndürür. Adın tamamı yoksa kelimelerine bakar ('beyaz peynir' -> peynir). Yoksa None."""
    ad = ad_duzenle(malzeme_adi)
    if ad in MALZEMELER:
        return MALZEMELER[ad]
    for kelime in ad.split():
        if kelime in MALZEMELER:
            return MALZEMELER[kelime]
    return None


def kategori_bul(malzeme_adi):
    """Malzemenin kategorisini döndürür; listede yoksa 'diger'."""
    kayit = malzeme_kaydi_bul(malzeme_adi)
    if kayit is None:
        return 'diger'
    return kayit[0]


def fluent_adi_bul(malzeme_adi):
    """Malzemeye eşleşen Fluent görsel adını döndürür; özel eşleşme yoksa kategorinin görselini."""
    kayit = malzeme_kaydi_bul(malzeme_adi)
    if kayit is None or kayit[1] is None:
        return KATEGORI_GORSELLERI[kategori_bul(malzeme_adi)]
    return kayit[1]


def malzeme_gorseli(malzeme_adi):
    """Malzeme için {'yol': static yolu ya da '', 'ikon': yedek ikon adı, 'fluent': görsel adı} döndürür.

    Görsel dosyası diskte varsa 'yol' dolu gelir; yoksa şablon çizgi ikonu gösterir.
    """
    fluent_adi = fluent_adi_bul(malzeme_adi)
    dosya = gorsel_dosya_adi(fluent_adi)
    klasor = os.path.join(settings.BASE_DIR, 'dolap', 'static', 'dolap', 'malzemeler')
    yol = ''
    if os.path.exists(os.path.join(klasor, dosya)):
        yol = 'dolap/malzemeler/' + dosya
    return {'yol': yol, 'ikon': KATEGORI_IKONLARI[kategori_bul(malzeme_adi)], 'fluent': fluent_adi}
