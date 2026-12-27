<div align="center">

<img src="web/public/icon.svg" width="88" alt="">

# ClipChaser

**Yayının linkini ver, klipleri biz kovalayalım.**

Kick ya da Twitch sohbetinin koptuğu anları bulup altyazılı dikey kliplere çeviren<br>ücretsiz ve açık kaynak uygulama. Kendi bilgisayarında çalışır.<br>Yayıncılar, editörler ve izinli klip kanalları için.

[**Windows için indir**](../../releases/latest/download/ClipChaser-Setup.exe) · [Tanıtım sayfası](https://clipchaser.app) · [macOS ve Linux](#kurulum) · [English](README.en.md)

<img src="docs/images/tour-tr.gif" width="800" alt="Örneği açma, klip seçme, açılış yazısını yazma ve altyazı stilini değiştirme">

<sub>Uygulamayla gelen örnek. Beş saniyelik hazırlık süresi kesilmiştir.</sub>

</div>

## Yayından dikey formata

<img src="docs/images/before-after.webp" width="800" alt="Solda yayın, sağda açılış yazılı ve altyazılı dikey klip">

Solda orijinal yayın, sağda ClipChaser çıktısı: 1080x1920 MP4. YouTube Shorts, TikTok ve Reels ile uyumlu.

## Nasıl çalışır?

**1. Yayın linki.** Kick ya da Twitch'teki geçmiş yayının linki yeterli. Önceden kayıt ya da bot kurulumu gerekmez.

**2. Sohbet analizi.** Mesaj yoğunluğu ve gülme oranı ölçülür, öne çıkan anlar belirlenir. Yayının tamamı değil, yalnızca bu bölümler indirilir.

<img src="docs/images/graph-tr.png" width="800" alt="Zamana göre sohbet yoğunluğu, seçilen iki an sarı">

**3. Düzenleme.** Açılış yazısı, on altyazı stili, kesme, kadraj ve sansür tek ekranda, canlı önizlemeyle.

<img src="docs/images/styles-tr.png" width="420" alt="On altyazı stili: patlayan, çarpan, büyüyen, yumuşak, dolan, daktilo, neon, kutulu, zeminli, sabit">

**4. Dışa aktarma.** Klip, kapak resmi, başlık önerileri ve açıklama metniyle birlikte paylaşıma hazır.

## Performans

1 saatlik Kick yayını yaklaşık **5 dakikada** taranır. Klipler tarama bitmeden, bulundukça listeye eklenir.

| Kick yayını | İlk klip | Tüm klipler | |
|---|---|---|---|
| 45 dakika | 2,5 dk | 3,5 dk | ölçüm |
| 1 saat | | 5 dk | tahmin |
| 3 saat | | 13 dk | tahmin |
| 4,5 saat | 3,5 dk | 19 dk | ölçüm |
| 7 saat | | 29 dk | tahmin |

<sub>Ölçümler NVIDIA RTX 3050 Ti ekran kartlı bir dizüstünde, konuşma modeli inmişken yapıldı. Süre, internet hızına ve bilgisayara göre değişir.</sub>

Kick kanalının linki yapıştırıldığında her yayının yanında tahmini süresi, tarama sırasında da kalan süre görünür. Yarıda kesilen tarama kaldığı yerden devam eder.

## Güven ve gizlilik

| | |
|---|---|
| **Yerel çalışma** | Tüm işlemler kendi bilgisayarında yapılır. Videoların bize yüklenmez. |
| **Hesap gerekmez** | Üyelik, API anahtarı, reklam ve kullanım takibi yoktur. |
| **Filigran yok** | Videoya yalnızca kanal adı eklenir, istenirse kapatılır. |
| **Açık kaynak** | Kodun tamamı incelenebilir. |
| **Otomatik test** | Her sürüm yayınlanmadan önce temiz bir Windows ortamında kurulur, klip üretir ve kaldırılır. |

## Öne çıkan özellikler

- **Metin üzerinden kurgu:** altyazıdaki kelimeyi düzeltme, sansürleme ya da videodan çıkarma.
- **Küfür sansürü:** altyazıda yıldız, seste bip. Kelime listesi düzenlenebilir.
- **Bulanıklaştırma:** ekrandaki isim, telefon ve mesajları gizleme.
- **Bildirim:** istersen tarama bitince Windows haber verir, pencere kapalıyken de.
- **Kanal takibi:** ClipChaser açıkken yeni yayın kayıtlarını otomatik tarama.
- **Klip kontrolü:** bipsiz küfür, eksik ya da şüpheli altyazı, karanlık görüntü ve sohbetin gülmediği anlar işaretlenir. İstersen sorunsuz klipler kendiliğinden hazırlanır. Tahmine dayanır, küfür ve altyazı kontrolü NVIDIA ekran kartı ister.
- **Telif uyarısı:** TV ya da film gibi görünen klipleri işaretleme. Tahmine dayanır, müziği algılamaz.
- **Kişiselleştirme:** özel yazı tipi, ses, kayıtlı stil ve sözlük; sessiz bölümleri çıkarma; aynı andan birden fazla sürüm.

| Kaynak | Analiz yöntemi |
|---|---|
| Kick, geçmiş yayın | Sohbet |
| Twitch, geçmiş yayın | Sohbet |
| Bilgisayardaki video | Ses yüksekliği |

## Kurulum

**Windows:** [ClipChaser-Setup.exe](../../releases/latest/download/ClipChaser-Setup.exe) (26 MB) dosyasını indirip çalıştır. Yönetici izni gerekmez. ClipChaser kendi penceresinde açılır. Pencereyi kapatınca, süren iş varsa bitirip kendiliğinden kapanır.

> Kurulum dosyası henüz imzalı değildir, Windows "Bilgisayarınızı korudu" uyarısı gösterebilir. Dosyayı bu sayfadan indirdiysen **Ek bilgi** ve **Yine de çalıştır** adımlarıyla devam edebilirsin.

**macOS ve Linux:** [Releases](../../releases/latest) sayfasındaki `ClipChaser-x.y.z.zip` dosyasını çıkarıp `./start.sh` komutunu çalıştır. Otomatik testler iki sistemde de geçiyor, gerçek kullanıcı denemesi henüz yapılmadı.

Gerekli bileşenler kurulum sırasında, macOS ve Linux'ta ilk açılışta indirilir: diskte yaklaşık 800 MB, NVIDIA ekran kartında ek 2 GB. Konuşma modeli (1,6 GB) ilk yayınla birlikte iner. Denemek için ana sayfadaki **Örnekle dene** düğmesi yeterli.

## Sık sorulanlar

- **Ekran kartı gerekli mi?** Hayır. NVIDIA ekran kartı altyazıyı yaklaşık 13 kat hızlandırır: bir dakikalık klip 44 saniye yerine 3 saniye.
- **Yayın açılmıyor.** Kick ve Twitch sitelerinde değişiklik yapmış olabilir. Ayarlar'dan video indiriciyi güncelle. Aboneye özel yayınlar desteklenmez.
- **Nasıl güncellenir?** Kendiliğinden: yeni sürüm arka planda iner, ClipChaser'ı kapatınca ekran göstermeden kurulur. Ayarlar'dan kapatabilirsin. (Windows)
- **Bir hata kodu gördüm.** Anlamı [hata kodları](docs/hata-kodlari.md) listesinde. Mesajdaki **Sorun bildir** raporu kodla birlikte hazırlar.
- **Hangi yayınlar kullanılabilir?** Yalnızca kendi yayınların ya da izin aldığın yayınlar. ClipChaser'ın Kick ya da Twitch ile bağlantısı yoktur.

Dosyaların nasıl derlendiği, imzalanması ve kimin onayladığı: [kod imzalama politikası](docs/code-signing-policy.md) (İngilizce).

<details>
<summary><b>Gizlilik ayrıntıları</b></summary>

- Hesap, reklam ve kullanım takibi yok. Videoların, sohbet kayıtların ve ayarların kendi bilgisayarında durur, bize hiçbir şey gelmez.
- Panel yalnızca senin bilgisayarından açılır. Başka siteler onu okuyamaz, kendi içinde gösteremez.
- İnternete şunlar için bağlanır: yayın ve sohbet (Kick, Twitch), konuşma ve görüntü modelleri (Hugging Face), programın parçaları (Astral, PyPI, GitHub) ve yeni sürümü aramak ile indirmek (GitHub). Bu siteler, tarayıcıyla girdiğinde olduğu gibi IP adresini görür.
- Sohbetten mesajlar okunur, izleyici adları alınmaz. Tarama bitince izleyicilerin hesap numaraları sıra numarasına çevrilir. Mesajların metni, yayını silene kadar kalır.
- Bir yayını silince videosu, sohbeti ve klipleri de silinir. Dosya o an kullanılıyorsa bir sonraki açılışta silinir.
- Hepsini kaldırmak için ClipChaser'ı Windows Ayarlar'dan kaldır (zip kullandıysan klasörünü sil), sonra ClipChaser'da **Ayarlar > Depolama** altında yazan veri klasörünü sil. Kliplerin orada durduğu için kaldırma ona dokunmaz. Konuşma modellerini önce Ayarlar'dan sil; kullanılan model `.cache/huggingface/hub` klasöründe kalır.

</details>

## Lisans

[AGPL-3.0](LICENSE), Copyright (C) 2026 BEBCODE. Kullanabilir, değiştirebilir, dağıtabilirsin. Değiştirdiğin sürümü dağıtır ya da internet üzerinden sunarsan kaynağını da aynı lisansla vermelisin. ClipChaser adı ve logosu lisansa dahil değildir. Örnek yayın ClipChaser için yapıldı: oyun da yayıncı da çizim, ses yapay. `engine/clipchaser/assets` içindeki yazı tipleri SIL Open Font License ile dağıtılır, sesler CC0 ([kaynaklar](engine/clipchaser/assets/sounds/CREDITS.md)).
