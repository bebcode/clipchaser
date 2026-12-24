<div align="center">

<img src="web/public/icon.svg" width="88" alt="">

# ClipChaser

**Yayının linkini ver, klipleri biz kovalayalım.**

Kick ya da Twitch sohbetinin koptuğu anları bulup altyazılı dikey kliplere çeviren<br>ücretsiz ve açık kaynak uygulama. Kendi bilgisayarında çalışır.<br>Yayıncılar, editörler ve izinli klip kanalları için.

[**Windows için indir**](../../releases/latest/download/ClipChaser-Setup.exe) · [macOS ve Linux](#kurulum) · [English](README.en.md)

<img src="docs/images/tour-tr.gif" width="800" alt="Örneği açma, klip seçme, açılış yazısını yazma ve altyazı stilini değiştirme">

<sub>Uygulamayla gelen örnek. Hazırlanırken geçen beş saniye kesildi.</sub>

</div>

## Yayından Shorts'a

<img src="docs/images/before-after.webp" width="800" alt="Solda yayın, sağda açılış yazılı ve altyazılı dikey klip">

Solda yayın, sağda ClipChaser'ın çıkardığı klip. YouTube Shorts, TikTok ve Reels için hazır (1080x1920 MP4).

## Nasıl çalışır?

**1. Biten yayının linkini yapıştır.** Kayıt almana, bot kurmana ya da canlıda olmana gerek yok.

**2. Anları sohbet seçer.** ClipChaser yayının sohbetini okur, Kick'te de. İnsanların en çok yazıp güldüğü yerleri alır, yayının yalnızca o kısımlarını indirir.

<img src="docs/images/graph-tr.png" width="800" alt="Zamana göre sohbet yoğunluğu, seçilen iki an sarı">

**3. Kendine göre düzenle.** Klibi beğen ya da ele, açılış yazısını yaz, on altyazı stilinden birini seç, kes, sansürle. Sonucu düzenlerken görürsün.

<img src="docs/images/styles-tr.png" width="420" alt="On altyazı stili: patlayan, çarpan, büyüyen, yumuşak, dolan, daktilo, neon, kutulu, zeminli, sabit">

**4. İndir.** Başlık önerileri ve açıklama kopyalanmaya hazır gelir.

## Neden güvenebilirsin?

| | |
|---|---|
| **Videoların sende kalır** | Her şey kendi bilgisayarında yapılır. Bize hiçbir şey yüklenmez, bir sunucumuz da yok. |
| **Hesap, reklam, takip yok** | Giriş yapmazsın, API anahtarı da gerekmez. |
| **Bizim filigranımız yok** | Yalnızca kendi kanal adın yazar, istersen onu da kapatırsın. |
| **Açık kaynak** | Kodu isteyen herkes okuyabilir. |
| **Her sürüm önce denenir** | Boş bir Windows bilgisayar onu otomatik kurar, bir klip hazırlar ve kaldırır. |

## Başka neler yapar?

- **Kelimeyle kurgu:** altyazıdaki kelimeye tıkla; düzelt, sansürle ya da videodan çıkar.
- **Küfür sansürü:** yazıda yıldız, seste bip. Listeyi istediğin gibi değiştirirsin.
- **Gizleme:** ekrandaki ismi, telefonu ya da mesajı bulanıklaştır.
- **Kanal takibi:** ClipChaser açıkken yeni yayın kaydı çıkınca kendiliğinden taranır.
- **Telif uyarısı:** TV ya da film gibi görünen klipler işaretlenir. Tahmindir, müziği duymaz; son karar senin.
- **Dahası:** kendi yazı tiplerin, seslerin, kayıtlı stillerin ve sözlüğün, sessiz yerleri çıkarma, aynı andan birkaç sürüm.

| Çalıştığı yer | |
|---|---|
| Kick, geçmiş yayın | sohbete göre |
| Twitch, geçmiş yayın | sohbete göre |
| Bilgisayarındaki video | ses yüksekliğine göre |

## Kurulum

**Windows:** [ClipChaser-Setup.exe](../../releases/latest/download/ClipChaser-Setup.exe) dosyasını (32 MB) indir, çift tıkla. Yönetici izni istemez.

> Dosya henüz imzalı olmadığı için Windows "Bilgisayarınızı korudu" diyebilir. Bu sayfadan indirdiysen **Ek bilgi**, sonra **Yine de çalıştır** de.

**macOS ve Linux:** [Releases](../../releases/latest) sayfasından `ClipChaser-x.y.z.zip` dosyasını indir, klasöre çıkar, `./start.sh` çalıştır. Testler ikisinde de geçiyor, ama orada henüz kimse kullanmadı.

İlk açılışta gerisi iner: diskte yaklaşık 700 MB, NVIDIA kartın varsa 2 GB daha. Konuşma modeli (1,6 GB) ilk yayınınla birlikte gelir. Sonra **Örnekle dene**'ye bas ya da linkini yapıştır.

## Merak edilenler

- **Ne kadar sürer?** 45 dakikalık Kick yayınında ilk klip 2,5 dakikada, altı klibin hepsi 3,5 dakikada geldi (NVIDIA kartlı dizüstü). Hesaba göre 7 saatlik yayın yaklaşık 26 dakika sürer. Kapatıp sonra devam edebilirsin.
- **Ekran kartı şart mı?** Hayır. NVIDIA kart altyazıyı yaklaşık 13 kat hızlandırır: bir dakikalık klip 44 saniye yerine 3 saniye.
- **Yayın açılmıyor mu?** Kick ve Twitch sitelerini değiştiriyor. Önce Ayarlar'dan video indiriciyi güncelle. Aboneye özel yayınlar desteklenmiyor.
- **Yalnızca kendi yayınını ya da iznin olan yayınları kullan.** ClipChaser, Kick ya da Twitch'in uygulaması değildir.

<details>
<summary><b>Gizlilik, ayrıntılı</b></summary>

- Hesap, reklam ve kullanım takibi yok. Videoların, sohbet kayıtların ve ayarların kendi bilgisayarında durur, bize hiçbir şey gelmez.
- Panel yalnızca senin bilgisayarından açılır. Başka siteler onu okuyamaz, kendi içinde gösteremez.
- İnternete şunlar için bağlanır: yayın ve sohbet (Kick, Twitch), konuşma ve görüntü modelleri (Hugging Face), programın parçaları (Astral, PyPI, GitHub). Bu siteler, tarayıcıyla girdiğinde olduğu gibi IP adresini görür.
- Sohbetten mesajlar okunur, izleyici adları alınmaz. Tarama bitince izleyicilerin hesap numaraları sıra numarasına çevrilir. Mesajların metni, yayını silene kadar kalır.
- Bir yayını silince videosu, sohbeti ve klipleri de silinir. Dosya o an kullanılıyorsa bir sonraki açılışta silinir.
- Hepsini kaldırmak için ClipChaser'ı Windows Ayarlar'dan kaldır (zip kullandıysan klasörünü sil), sonra ClipChaser'ın Ayarlar'ında **Boş alan** altında yazan veri klasörünü sil. Kliplerin orada durduğu için kaldırma ona dokunmaz. Konuşma modellerini önce Ayarlar'dan sil; kullanılan model `.cache/huggingface/hub` klasöründe kalır.

</details>

## Lisans

[AGPL-3.0](LICENSE), Copyright (C) 2026 BEBCODE. Kullanabilir, değiştirebilir, dağıtabilirsin. Değiştirdiğin sürümü dağıtır ya da internet üzerinden sunarsan kaynağını da aynı lisansla vermelisin. ClipChaser adı ve logosu lisansa dahil değildir. Örnek yayın ClipChaser için yapıldı: oyun da yayıncı da çizim, ses yapay. `engine/clipchaser/assets` içindeki yazı tipleri SIL Open Font License ile dağıtılır, sesler CC0 ([kaynaklar](engine/clipchaser/assets/sounds/CREDITS.md)).
