# Dolapta Ne Var? — Sunum Taslağı

Toplam 10 slayt, yaklaşık 12–15 dakika (canlı demo dahil).

---

## Slayt 1 — Dolapta Ne Var?

- Akıllı mutfak asistanı: fotoğraftan malzeme tanıma, stok, tarif önerisi
- Mühendislikte Bilgisayar Uygulamaları dönem projesi
- Django + OpenCV + Google Gemini

**Konuşmacı notu:** Kendini tanıt. "Akşam ne pişirsem diye dolaba bakıp ne yapacağını bilemediğin oldu mu?" sorusuyla başla. Projenin bu soruya cevap verdiğini söyle.

---

## Slayt 2 — Problem ve amaç

- Elde ne olduğunu bilmemek → israf ve gereksiz alışveriş
- Amaç: malzemeleri kolayca kaydetmek ve elindekiyle ne yapabileceğini görmek
- Eksik varsa ne alman gerektiğini net söylemek
- Ne yediğinin yaklaşık kalorisini görmek

**Konuşmacı notu:** Uygulamanın dört işini say: tanı, sakla, öner, düş. Sonraki slaytlarda her birinin nasıl yapıldığını göstereceğini söyle.

---

## Slayt 3 — Kullanılan teknolojiler

- Django: web sayfaları ve SQLite veritabanı
- OpenCV: fotoğrafı okuma, küçültme, JPEG'e çevirme
- Google Gemini API: fotoğraftaki malzemeleri JSON olarak tanıma
- Django test aracı: 98 otomatik test

**Konuşmacı notu:** Neden bu seçimler: Django'da veritabanı ve formlar hazır geliyor; OpenCV görüntü işlemede standart; Gemini'nin ücretsiz katmanı var ve görsel destekliyor. JavaScript framework kullanmadığını, sade tuttuğunu vurgula.

---

## Slayt 4 — Sistem mimarisi

- View'lar sadece formu okur, modülü çağırır, sayfayı döndürür
- İş mantığı `dolap/moduller/` altında 6 küçük modülde
- `birimler.py` tüm adet ↔ gram dönüşümünün tek yeri
- Modüller saf Python → kolay test

**Konuşmacı notu:** Rapordaki mermaid şemasını göster. Her modülü bir cümleyle anlat. "Dönüşümü tek yerde yazdım, böylece bir hata olursa tek yeri düzeltiyorum" de.

---

## Slayt 5 — Veri modeli

- Malzeme: ad, varsayılan birim, 1 adetin gramı, 100 g kalorisi
- StokKalemi: malzeme başına tek kayıt, miktar ve birim
- Tarif ve TarifMalzemesi: hangi yemek için hangi malzemeden ne kadar
- Aynı malzeme tekrar eklenince yeni satır değil, miktar toplanır

**Konuşmacı notu:** Yumurta örneğiyle anlat: yumurta adetle tutuluyor, 1 adet = 50 g, 100 g = 143 kcal. Stokta yumurtanın tek satırı olduğunu, OneToOne ilişkisiyle bunu veritabanının garanti ettiğini söyle.

---

## Slayt 6 — Fotoğraftan malzeme tanıma

- OpenCV: fotoğrafı oku → uzun kenarı 1024 piksele küçült → JPEG
- Gemini'ye fotoğraf + Türkçe kurallar + bilinen malzeme adları gönderilir
- Cevap JSON: `[{"ad": "soğan", "miktar": 2, "birim": "adet"}]`
- Kullanıcı tabloyu düzeltip onaylamadan stoğa hiçbir şey yazılmaz

**Konuşmacı notu:** Küçültmenin nedenini söyle: daha hızlı ve kotayı az kullanan istek. "Yapay zekâ yanılabilir, bu yüzden son söz kullanıcıda" de. Hata yönetimini kısaca anlat: anahtar yoksa ya da servis cevap vermezse uygulama çökmez, Türkçe mesaj gösterir; 20 saniye zaman aşımı var; servis meşgulse yedek modelle bir kez daha deneniyor.

---

## Slayt 7 — Tarif önerisi ve atomik stok düşme

- Karşılaştırma gram üzerinden; eksik tarifteki birimle gösterilir
- Adet eksikleri yukarı yuvarlanır: 1,2 adet eksik → "2 adet"
- "Yemeği yaptım": önce tüm malzemeler kontrol edilir, biri bile eksikse hiçbir şey düşülmez
- Düşme `transaction.atomic()` içinde: ya hepsi ya hiçbiri

**Konuşmacı notu:** Öneri cümlesini örnekle oku: "2 adet yumurta alırsan Menemen yapabilirsin." Atomikliği banka havalesine benzet: paranın bir hesaptan çıkıp diğerine girmemesi olmaz; burada da yarım düşme olmaz.

---

## Slayt 8 — Canlı demo

1. **Stoğu göster:** malzemeler, "Tahmini kcal" sütunu, toplam tahmini kalori
2. **Elle 1 soğan ekle:** soğan 2 → 3, yeni satır açılmıyor
3. **Fotoğraf yükle:** "Malzemeler tanınıyor..." → tahmin tablosu → bir satırın "Ekle" işaretini kaldır, miktar düzelt → "Onayla ve stoğa ekle"
4. **Tarifler:** üstte Menemen ve Peynirli Makarna; altta "1 adet yumurta alırsan Omlet yapabilirsin."
5. **Menemen → Yemeği yaptım:** "Afiyet olsun!"; domates 3 → 1, yumurta bitti ve listeden kalktı
6. **Menemen'i tekrar dene:** işlem reddedildi, "Yumurta: 2 adet eksik", stok değişmedi; tarifler sayfasında "2 adet yumurta alırsan Menemen yapabilirsin."

**Konuşmacı notu:** Sunumdan önce `python manage.py loaddata demo` çalıştır ve sunucuyu başlat. Tarayıcıyı yakınlaştır (Ctrl +). İnternet veya Gemini sorun çıkarırsa 3. adımda Türkçe hata mesajını göster, "bu yüzden elle ekleme hep çalışıyor" de ve elle eklemeyle devam et. Yedek olarak, önceden çekilmiş fotoğraf ve sonuç tablosunun ekran görüntüsünü hazır tut.

---

## Slayt 9 — Testler

- 98 otomatik test, hepsi geçiyor
- Stok, kalori, tarif eşleştirme, yemeği yaptım, görüntü işleme, Gemini modülü
- Gemini testleri sahte (mock) istemciyle: anahtarsız ve internetsiz çalışır
- Gerçek tanıma kalitesi elle denenir

**Konuşmacı notu:** En önemli testi anlat: eksik malzeme varken "Yemeği yaptım"a basılınca stoktaki tüm kayıtların önceki ve sonraki hâli karşılaştırılıyor, hiçbirinin değişmediği doğrulanıyor. Mock'u şöyle açıkla: "Gemini'nin yerine aynı şekilde cevap veren sahte bir nesne koyuyorum; böylece kendi kodumu servisten bağımsız test ediyorum."

---

## Slayt 10 — Sınırlamalar ve gelecek

- Kalori tahminidir; görüntü tanıma yanılabilir (bu yüzden kullanıcı onayı var)
- Ücretsiz Gemini katmanında kota ve gecikme olabilir
- Gelecek: dolap içi fotoğraf, son kullanma tarihi takibi, alışveriş listesi
- Teşekkürler, sorular?

**Konuşmacı notu:** Sınırlamaları dürüstçe söyle; her birinin uygulamada nasıl ele alındığını bağla (onay tablosu, Türkçe hata mesajı, elle ekleme). Gelecek fikirlerinden en çok son kullanma tarihi takibini öne çıkar: israfı azaltma amacına doğrudan hizmet ediyor.
