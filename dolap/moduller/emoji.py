# Malzeme ve tarif adlarına göre ekranda gösterilecek emojiyi seçer.
# Önemli fonksiyonlar: malzeme_emojisi (bilinmeyen malzemede 🥫), tarif_emojisi (adda kelime bulunamazsa
# kategorinin emojisi, o da yoksa 🍽️), kategori_emojisi.
# Önce adın tamamına bakılır; bulunamazsa ad içinde geçen bir kelime aranır ("beyaz peynir" -> 🧀).
from ..models import ad_duzenle

BILINMEYEN_MALZEME = '🥫'
BILINMEYEN_TARIF = '🍽️'

# Anahtarlar küçük harfle yazılır (veritabanındaki malzeme adları da küçük harflidir).
MALZEME_EMOJILERI = {
    'domates': '🍅',
    'yumurta': '🥚',
    'soğan': '🧅',
    'peynir': '🧀',
    'biber': '🫑',
    'patates': '🥔',
    'salatalık': '🥒',
    'makarna': '🍝',
    'pirinç': '🍚',
    'un': '🌾',
    'süt': '🥛',
    'yoğurt': '🥛',
    'tereyağı': '🧈',
    'zeytinyağı': '🫒',
    'zeytin': '🫒',
    'sarımsak': '🧄',
    'havuç': '🥕',
    'patlıcan': '🍆',
    'mısır': '🌽',
    'mantar': '🍄',
    'brokoli': '🥦',
    'marul': '🥬',
    'ıspanak': '🥬',
    'lahana': '🥬',
    'limon': '🍋',
    'elma': '🍎',
    'armut': '🍐',
    'muz': '🍌',
    'portakal': '🍊',
    'mandalina': '🍊',
    'çilek': '🍓',
    'üzüm': '🍇',
    'karpuz': '🍉',
    'avokado': '🥑',
    'ekmek': '🍞',
    'tavuk': '🍗',
    'et': '🥩',
    'kıyma': '🥩',
    'balık': '🐟',
    'sucuk': '🌭',
    'bal': '🍯',
    'tuz': '🧂',
    'fasulye': '🫘',
    'nohut': '🫘',
    'mercimek': '🫘',
    # Tam adıyla eşleşmesi gerekenler (kelime kelime aranırsa yanlış emoji çıkar: "bal kabağı" -> bal 🍯)
    'bal kabağı': '🎃',
    'pul biber': '🌶️',
    'sıvı yağ': '🌻',
    'asma yaprağı': '🍃',
    'yufka': '🫓',
    'maydanoz': '🌿',
    'nane': '🌿',
    'bulgur': '🌾',
    'irmik': '🌾',
    'şehriye': '🍝',
    'pırasa': '🥬',
    'ceviz': '🌰',
    'şeker': '🍬',
}

# Tarif adında geçen kelimeye göre emoji (tarif adları büyük harfle başlar, küçültülüp aranır).
TARIF_EMOJILERI = {
    'menemen': '🍳',
    'omlet': '🍳',
    'yumurta': '🍳',
    'salata': '🥗',
    'makarna': '🍝',
    'patates': '🥔',
    'pilav': '🍚',
    'çorba': '🥣',
    'pizza': '🍕',
    'kek': '🍰',
    'tost': '🥪',
    'böre': '🥟',   # hem "börek" hem "böreği" içinde geçer
    'köfte': '🧆',
    'tavuk': '🍗',
    'fasulye': '🫘',
    'nohut': '🫘',
    'karnıyarık': '🍆',
    'imam': '🍆',
    'sarma': '🍃',
    'pırasa': '🥬',
    'kısır': '🥗',
    'piyaz': '🥗',
    'sütlaç': '🍮',
    'helva': '🍮',
    'tatlı': '🍰',
    'çılbır': '🍳',
}


# Tarif adında tanıdık kelime yoksa kategorinin emojisi kullanılır (fotoğrafsız yapay zekâ tarifleri için).
KATEGORI_EMOJILERI = {
    'kahvalti': '🍳',
    'corba': '🥣',
    'ana_yemek': '🍲',
    'zeytinyagli': '🫒',
    'pilav_makarna': '🍚',
    'salata': '🥗',
    'tatli': '🍰',
}


def kategori_emojisi(kategori):
    """Kategorinin emojisini döndürür (corba -> 🥣). Bilinmeyen kategoride 🍽️."""
    return KATEGORI_EMOJILERI.get(kategori, BILINMEYEN_TARIF)


def malzeme_emojisi(malzeme_adi):
    """Malzeme adına uyan emojiyi döndürür. Bulamazsa 🥫 döndürür."""
    ad = ad_duzenle(malzeme_adi)   # küçük harf, Türkçe I/İ doğru

    # 1. Adın tamamı listede mi? (domates -> 🍅)
    if ad in MALZEME_EMOJILERI:
        return MALZEME_EMOJILERI[ad]

    # 2. Adın içindeki kelimelerden biri listede mi? (beyaz peynir -> peynir -> 🧀)
    for kelime in ad.split():
        if kelime in MALZEME_EMOJILERI:
            return MALZEME_EMOJILERI[kelime]

    return BILINMEYEN_MALZEME


def tarif_emojisi(tarif_adi, kategori=''):
    """Tarif adında geçen kelimeye göre emoji döndürür (Peynirli Makarna -> 🍝).

    Bulamazsa kategorinin emojisini (Ana yemek -> 🍲), kategori de yoksa 🍽️ döndürür.
    """
    ad = ad_duzenle(tarif_adi)
    for kelime, emoji in TARIF_EMOJILERI.items():
        if kelime in ad:
            return emoji
    return kategori_emojisi(kategori)
