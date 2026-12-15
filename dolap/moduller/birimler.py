# Birim işlemleri: adet <-> gram dönüşümü ve miktarı okunaklı yazma.
# Önemli fonksiyonlar: gram_cinsinden, birime_cevir, miktar_yazisi.
# Adet-gram dönüşümü SADECE bu dosyada yapılır, başka yerde yazılmaz.


def gram_cinsinden(malzeme, miktar, birim):
    """Miktarı grama çevirir. Adet ise miktar * malzemenin adet gramı, gram ise aynen."""
    if birim == 'adet':
        if malzeme.adet_gram <= 0:
            raise ValueError(f'"{malzeme.ad}" için 1 adetin kaç gram olduğu bilinmiyor.')
        return miktar * malzeme.adet_gram
    return miktar


def birime_cevir(malzeme, miktar, kaynak_birim, hedef_birim):
    """Miktarı bir birimden diğerine çevirir (adet <-> gram)."""
    if kaynak_birim == hedef_birim:
        return miktar
    gram = gram_cinsinden(malzeme, miktar, kaynak_birim)
    if hedef_birim == 'adet':
        if malzeme.adet_gram <= 0:
            raise ValueError(f'"{malzeme.ad}" için 1 adetin kaç gram olduğu bilinmiyor.')
        return gram / malzeme.adet_gram
    return gram


def sayi_yazisi(miktar):
    """Tam sayıysa ondalıksız (2), değilse tek ondalık (150.5) yazar."""
    if float(miktar).is_integer():
        return str(int(miktar))
    return f'{miktar:.1f}'


def miktar_yazisi(miktar, birim):
    """Miktarı birimiyle okunaklı yazar: '2 adet', '150.5 g'."""
    if birim == 'gram':
        birim = 'g'
    return f'{sayi_yazisi(miktar)} {birim}'
