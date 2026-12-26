# Hata kodları

ClipChaser her hatada ne olduğunu, ne yapılacağını ve bir kod yazar. Kod, yardım isterken işi hızlandırır:
**Ayarlar > Uygulama > Sorun bildir** raporu kodla birlikte hazırlar, göndermeden önce ne gittiğini görürsün.

Kurallar: bir numara başka bir hata için yeniden kullanılmaz. Metin nedeni bilmiyorsa bilmediğini söyler, tahmin etmez.
Metinler `web/src/lib/i18n.ts`, numaralar `web/src/lib/errors.ts` içindedir. `errors.test.ts` bu listeyle uyuşmalarını sınar.

## Yayın ve sitesi

| Kod | Ekranda yazan |
|---|---|
| CC-101 | Bu bir Kick ya da Twitch linki değil. YouTube desteği yakında. |
| CC-102 | Bu bir Kick ya da Twitch linki değil. YouTube desteği yakında. |
| CC-103 | Kanal bulunamadı. Adını kontrol et. |
| CC-104 | Yayın bulunamadı. Linki kontrol et. |
| CC-105 | Yayın bulunamadı. Silinmiş ya da süresi dolmuş olabilir. |
| CC-106 | Bu yayın yalnızca abonelere açık. |
| CC-107 | Video adresi alınamadı. Ayarlar'dan video indiriciyi güncelleyip yeniden dene. |
| CC-108 | Yayının videosu yok. Yayın sürüyorsa bitmesini bekle. |
| CC-109 | Sohbet kaydı okunamadı. Biraz bekleyip yeniden dene. |
| CC-110 | Siteye ulaşılamadı. Biraz bekleyip yeniden dene. |
| CC-111 | Site isteği reddetti. Biraz bekleyip yeniden dene. |
| CC-112 | Klip üç denemede de indirilemedi. İnternet bağlantını kontrol edip yeniden dene. Yayın silindiyse klip artık indirilemez. |

## Video ve dosyalar

| Kod | Ekranda yazan |
|---|---|
| CC-201 | Video okunamadı. Dosya bozuk olabilir. |
| CC-202 | Dosyada ses yok; anlar sesten bulunuyor. |
| CC-203 | Bu dosya türü desteklenmiyor. MP4, MKV, MOV ya da WebM seç. |
| CC-204 | Resim okunamadı. PNG ya da JPG seç. |
| CC-205 | Dosya 8 MB'tan küçük olmalı. |
| CC-206 | Klip 3 ile 180 saniye arasında olmalı. |
| CC-207 | Kesit henüz indirilmedi. İnmesini bekle. |
| CC-208 | Video işlenemedi. Yeniden dene. Yine olursa bize bildir. |
| CC-209 | Klipten resim alınamadı. Başka bir an seç. |
| CC-210 | Yüz bulunamadı. Kameraya baktığın bir fotoğraf seç. |
| CC-211 | Bu dosya font olarak açılamadı. TTF ya da OTF seç. |
| CC-212 | Bu dosya ses olarak açılamadı. MP3 ya da WAV seç. |
| CC-213 | Konuşma modeli indirilemedi. İnternet bağlantını kontrol edip yeniden dene. |
| CC-214 | Bu model kullanılıyor. Önce başka bir model seç. |
| CC-215 | Model indirilemedi. İnternet bağlantını kontrol edip yeniden dene, kaldığı yerden sürer. |

## Bilgisayar

| Kod | Ekranda yazan |
|---|---|
| CC-301 | Yeterli boş alan yok. Biraz yer açıp yeniden dene. |
| CC-302 | Yayınların taşınıyor. Bitince yeniden dene. |
| CC-303 | Böyle bir klasör yok. Tam yolunu yaz ya da Seç'e bas. |
| CC-304 | Yayınların zaten burada. |
| CC-305 | Bu klasör ClipChaser'ın kendi içinde. Başka bir yer seç. |
| CC-306 | Burada dolu bir ClipChaser klasörü var. Başka bir yer seç. |
| CC-307 | Klasör CLIPCHASER_DATA ile belirlenmiş. |
| CC-308 | Taşınamadı, her şey eski yerinde duruyor. Klasöre yazma iznin olduğuna bak. |
| CC-309 | Klasör penceresi açılmadı. Yolu elle yaz. |
| CC-310 | Bu iş zaten sürüyor. Bitmesini bekle. |

## Kurulum ve güncelleme

| Kod | Ekranda yazan |
|---|---|
| CC-401 | Kurulumun kalan parçaları indirilemedi. İnternet bağlantını kontrol edip yeniden dene. |
| CC-402 | Kurulum için diskte yer kalmadı. Biraz yer açıp yeniden dene. |
| CC-403 | Windows bir dosyanın yazılmasına izin vermedi. Dosyayı antivirüs kullanıyor olabilir. Biraz bekleyip yeniden dene. |
| CC-404 | Kurulum bilinmeyen bir nedenle tamamlanamadı. Yeniden dene. Yine olursa bize bildir. |
| CC-405 | NVIDIA kartının parçaları inmedi. ClipChaser çalışır ama yavaş kalır. |
| CC-411 | Yeni sürüm sorulamadı. İnternet bağlantını kontrol et. |
| CC-412 | Yeni sürüm indirilemedi. İnternet bağlantını kontrol edip yeniden dene. Şimdiki sürüm çalışmaya devam ediyor. |
| CC-413 | İnen dosya yayınladığımızla aynı değil, bu yüzden kurulmadı. Yeniden dene. |
| CC-414 | Yeni sürüm bu bilgisayarda çalışmadı, bu yüzden kurulmadı. Şimdiki sürüm çalışmaya devam ediyor. |
| CC-415 | Yeni sürümün kurulumu yarıda kaldı. Klipler yerinde duruyor. Ayarlar > Uygulama'dan yeniden dene. |
| CC-416 | Süren bir iş var. Bitince yeniden dene. |
| CC-417 | Güncelleme bilinmeyen bir nedenle yapılamadı. Şimdiki sürüm çalışmaya devam ediyor. Yine olursa bize bildir. |
| CC-418 | Video indirici güncellenemedi. İnternet bağlantını kontrol edip yeniden dene. |

## ClipChaser'ın kendisi

| Kod | Ekranda yazan |
|---|---|
| CC-901 | ClipChaser kapanmış ya da cevap vermiyor. Kapatıp yeniden aç. |
| CC-902 | Beklenmeyen bir hata oldu. Yeniden dene. Yine olursa bize bildir, nedenine bakalım. |
| CC-903 | Girilen değerlerden biri kabul edilmedi. Kontrol edip yeniden dene. |
| CC-904 | Bu kayıt artık yok, silinmiş olabilir. Yayınlar sayfasına dön. |
| CC-905 | Bu istek ClipChaser'ın kendi penceresinden gelmedi ve reddedildi. ClipChaser'ı kısayolundan aç. |
| CC-906 | Bu sayfa açılırken bir hata oldu. Klipler ve ayarlar yerinde duruyor. |
