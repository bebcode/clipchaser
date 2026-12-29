# ClipChaser: tasarım

Tarih: 2026-12-23. Durum: v1 çalışıyor.

Ad: 24 Aralık 2026'da Hypecut'tan ClipChaser'a geçti, eski adı aynı işi yapan başka ürünler kullanıyordu. Logo: klibi kovalayan oynat tuşu
(`web/public/icon.svg`; `engine/clipchaser/assets/clipchaser.ico` ondan çizildi). Slogan: "Yayının linkini ver, klipleri biz kovalayalım."

## Amaç

Yayıncı, Kick/Twitch yayın linkini yapıştırır; araç sohbetin patladığı anları bulur; yayıncı beğendiklerini
tarayıcıda düzenler ve dikey (1080x1920) klip olarak indirir. Herkesin kurabileceği, kendi bilgisayarında çalışan araç.

## Kapsam dışı (v1)

Otomatik YouTube/TikTok yükleme, üyelik, ödeme, barındırılan sürüm, aboneye özel yayınlar.

## Yaklaşımlar

- **Seçilen: yerel panel.** Sunucu gideri yok, videolar kullanıcıda kalır. Bedeli: kurulum gerekir.
- Barındırılan site: kurulumsuz ama GPU ve depolama gideri var.

## Parçalar

- `engine/`: Python, FastAPI, SQLite. Kaynak okuma, an bulma, yazıya dökme, render, iş kuyruğu. Derlenmiş paneli de sunar.
- `web/`: React, Vite, Tailwind, shadcn/ui. Yalnızca `/api` ile konuşur.
- Tanıtım sayfası ayrı repodadır: `burakemrebasturk/clipchaser-site` (https://clipchaser.app). Yeni sürümde oradaki `downloads/index.html` da güncellenir.

## Akış ve kuyruk

`scan` (sohbeti örnekle, anları bul) → her aday için `fetch` (yalnızca o kesiti indir, kamerayı bul)
→ "Beğen" ile `transcribe` → `check` (hata ara) → "Render" ile `render`.

Üç hat: `scan` 1, `fetch` 2, `heavy` (transcribe + check + render) 1. Ağır hat tek, çünkü Whisper ve ffmpeg aynı makineyi paylaşır.
Uygulama kapanırsa yarım işler açılışta kuyruğa döner; sohbet taraması kaldığı yerden sürer.

## Ölçümlere dayalı kararlar (2026-12-23, RTX 3050 Ti, i7-11800H)

- Kick sohbeti: ~100 isteklik ani yük serbest, sonra saniyede ~1,6 istek; fazlası 429, ısrar edilirse bağlantı kesilir.
  Bu yüzden saniyede 1,2 istekte kalınır.
- Kick `history?cursor=` her istekte son ~25 mesajı verir (~13 sn). `start_time` yalnızca 5 sn veriyordu.
- Örnekleme 15 sn. Dört tam sohbet kaydında, tam sayımın seçtiği 32 anın 29'u ilk 12 adayda çıktı. 20 sn'de 20, 30 sn'de 23.
  Boşluklar iyimser tahmin edilir; adayların çevresi tamamen okunur ve sıralama durulana kadar yinelenir.
- Kick yayını, klipleri inene kadar (24 Aralık 2026, model önceden inmiş): 45 dakikalık 216 sn, 4 sa 32 dk'lık 1144 sn; ilk klip 153 ve 211 sn. Paneldeki
  tahmin (`kickMinutes`) bu iki ölçümden geçen doğrudur: 0,5 dk + saat başına 4,1 dk. 7 saat hesapla 29 dakika. Kesilirse kaldığı yerden sürer.
- `h264_nvenc` render'ı hızlandırmadı (6,1 / 6,3 sn; darboğaz filtreler) ve dosyayı 4 kat büyüttü. `libx264` kullanılıyor.
- Kick segmentlerinin uzantısı yok; ffmpeg'e `-extension_picky 0` ve izin listeleri verilir.

- Twitch: 38 dakikalık yayın yarım dakikada tarandı.
- Kamera düzeni yalnızca yüzün çevresinde gerçek bir çerçeve ölçülürse kendiliğinden seçilir; oyun karakterlerinin yüzü
  kamera sanılıyordu. Çerçevesiz yüz, editörde öneri olarak kalır.
- Bir klibin çerçevesi başka klipten kopyalanınca (`cam_by_size`) oy sayılmaz, yalnızca yüzün çevresinde ölçülen (`measured`) sayılır.
  3 Aralık yayınında kamera hiç yoktu, ama tek yanlış ölçüm kopyalanarak üç oy oluyordu (27 Aralık 2026). Çerçeve başka kliplerde
  ancak iki bağımsız ölçüm anlaşınca aranır. Kapaktaki yüz de önce böyle bir çerçeveden, yoksa kanalın başka gününden, o da yoksa
  klibin kendi kutusundan gelir. Tek klipte görülen yanlış kutu videoda hâlâ kalabilir: genişliği gerçek kameraya çok yakın.
- Çizgilerinden biri zayıf çerçeve yalnızca içinde yüz varsa kabul edilir: 12 Aralık yayınında oyunun bir köşesi böyle kamera
  sanıldı ve hazır videoya girdi.
- Whisper bazen takılıp aynı kelimeyi yazar ("Hüseyin" 18 kez). Tekrarlar en az 6 fazla kelime edince klip önceki metin kapalı olarak bir kez daha
  dinlenir; tekrar orada yarıya inmediyse gerçekten söylenmiştir. Kelime olasılıkları ve sıkışma oranı bunu ele vermedi.
- Az yazanı olan yayında eşik önce 5, yer kalırsa 3 kişiye iner. 37 kişinin yazdığı seyreltilmiş sohbette 1 yerine 5 an çıktı,
  beşi de tam sohbetin listesiyle örtüştü. Kalabalık yayınların listesi değişmedi.
- Kalabalık sohbet komik an demek değil: çekiliş, selam ve veda da kalabalık. Elle seçilmiş 46 klip (11 Kick yayını, tek kanal)
  ile elenen adaylar karşılaştırıldı: gülenlerin oranı ayırt ediyor (AUC 0,75), mesaj sayısı etmiyor (0,37).
  Bu yüzden önce kalabalık anlar bulunur, sonra en çok gülünenler kalır. Gülme tek başına bulucu olarak kötüydü (izlenen videolara
  da gülünüyor); yalnızca sıralamada kullanılır.
- 27 Aralık 2026: istenenin 1,5 yerine 3 katı an bulunur, gülme rastgele harflerden de ("sjsjsj") tanınır, `!komut`lar ve kalabalığın
  aynı anda yazdığı tek kelime sayılmaz. Yöntemi gizlenerek puanlanan 3 yayında, yöntem başına 16 anda: eskisi 5 iyi, 7 orta, 4 kötü;
  yenisi 8, 7, 1. Örnek küçük ve tek kanal. Sesli harfi bol karışık yazı ("hakahakhska") hâlâ kaçıyor.
- Sohbet, olay bitmeden gülüyor: olay tepeden ortanca 6 sn sonra bitiyor. Klibe sondan 12 sn eklendi (`TAIL`); 24 olayda sonu kesilen
  9'dan 2'ye indi, klipler ortalama 8 sn uzadı. Elle kesilmiş 30 klipten ise biraz uzaklaşıyor (son farkı 9,3'ten 13,4 sn'ye):
  fazlasını kısaltmak, eksik sonu fark etmekten kolay. Başı daha geriden almak (28, 32 sn) belirgin fayda vermedi.
- Klip sayısı verilmezse saatte iki, en az 6, en çok 20.
- Denendi, eklenmedi: ses yüksekliğiyle an bulma (7 bilinen klibin ilk 14 adayda 0'ı), Kick'in otomatik altyazısı (Türkçe yayında
  yarısı Hintçe), Whisper'ın emin olmadığı kelimeleri işaretleme (hataların %29'unu yakaladı).
- Konuşmadan an bulma: 45 sn içinde en çok küfür ve hararetli kelime geçen yerler (`HEATED` + sansür listesi). Tek kanalın 8 yayınında
  elle seçilmiş 107 anın 34'ünü buldu, rastgele seçim yaklaşık 3 bulur. Şaşırma, gülme ve tekrar kelimeleri eklemek belirgin
  fayda sağlamadı. Seçilmiş anların bir kısmı zaten kelime aramasıyla bulunmuştu, gerçek başarı daha düşük olabilir.
  27 Aralık 2026: 6 yayında uygulamanın bulduğu 76 klip puanlandı. Konuşmadan gelen 35'in 16'sı kötüydü; sohbette yazanların 0,3'ten azı
  gülmüşse 7'de 7'si kötü. Bu yüzden sohbet varken konuşmanın payı yarıya indi ve gülünmeyen an alınmaz (en az 8 kişi yazmışsa).
  Ölçümde olmayan 1 Aralık yayınında 11 klipte eskisi 2 iyi / 6 orta / 3 kötü, yenisi 3 / 7 / 1. Benzetimde 68 klipte 20 iyi / 32 orta / 16 kötüden 21 / 37 / 10'a. Tek kanalda 28 ayar denendi: kötünün azalması güvenilir, iyinin
  artması değil. Havuzu 3 kattan büyütmek fayda vermedi. Sohbet yoksa adayların yarısı konuşmadan gelir. 6 sa 53 dk'lık yayında 14 adayla, elle seçilen 7 klipten bulunan 1'den 5'e çıktı.
  Döküm kaba zamanlıdır, altyazı için kullanılmaz.
- Az sohbet (29 Aralık 2026, `moments.thin`, `voice.py`): en kalabalık anların yarısından azında 8 kişi yazmışsa, ya da hiç an yoksa, anlar
  sohbetten ve küfürden değil yayındaki kahkahadan gelir. İki gerçek yayında (9 ve 16 kişi yazmış) eski yöntemin 8 klibinin 8'i zayıftı:
  sohbet kendi arasında gülüyordu. Kahkaha 0,40 eşiğiyle birinde 2 an buldu (biri iyi, biri orta; iyisini sohbet kaçırmıştı), belgesel
  izlenen ötekinde hiç bulmadı. 0,30 altındakiler zayıftı, bağırma hiçbir şey vermedi. Puanlar metinden verildi, klipler izlenmedi.
  An yoksa zayıf klip konmaz. Ses ya da model yoksa eski yol sürer. Kalabalık yayınlarda ve dosyalarda kahkaha aranmaz.
  Model AudioSet zipformer (Apache-2.0, 26 MB, işlemcide); özellikleri numpy ile çıkarılır, sherpa-onnx ile farkı ortalama 0,001.
  Bu klipler `quiet` işareti alabilir ve o zaman kendiliğinden hazırlanmaz. İşareti tek gülenle kaldırmak denendi, zayıf klipleri de
  geçirdiği için geri alındı.
- Dinleme en küçük yayın sürümünden yapılır ve sohbet okunurken sürer. NVIDIA kartı yoksa atlanır: CPU'da saatler sürer.
  6 sa 53 dk'lık yayın RTX 3050 Ti'de 7,5 dakikada döküldü (4 GB kart, 4'lü yığın).
- Yüz bulunamazsa aynı yayının başka klibinde ölçülen çerçeve, aynı sütunda her yükseklikte aranır. Yüzü dönük klibi buldu,
  kamerasız 22 klipte yanlış alarm vermedi.
- Render süresi sınırda: 60 fps 1080p kaynakta gerçek zamanın ~2 katı. Donanımla çözme, filtre iş parçacıkları ve videoyu
  bölüp paralel render etme denendi, hiçbiri hızlandırmadı.
- Whisper: model yükleme 5,4 sn, 68 sn'lik ses GPU'da 3,4 sn, CPU'da 8 iş parçacığıyla 44 sn. Model tarama bitince arkada yüklenir.
- Klip kesitinde `-ss` videonun anahtar karesine oturur ve sonraki kareye kadarki ses (1 sn'ye kadar) kayboluyordu.
  Bu yüzden her parça 3 sn erken açılır, tam başlangıç filtrede kesilir (`render.py`, `SEEK_EARLY`).
- yt-dlp `curl-cffi` olmadan kurulur: Chrome taklidiyle Kick yanıt vermiyordu, düz istek çalışıyor.

- Klip yazıya dökülünce, kullanıcı henüz dokunmadıysa, uçlar yakındaki cümle sınırına kayar (`moments.settle`). Bu kayma klibi 57 sn'nin üstüne çıkarmaz.
  16 klipte söz ortasında biten 6'dan 1'e, söz ortasında başlayan 6'dan 1'e indi.
- Kamera klibin tamamında bulunamazsa iki yarısına ayrı bakılır (sonradan açılan kamera). 39 klipte yeni yanlış alarm çıkmadı,
  ama yalnızca yarısında kamera olan bir klip örnekte yoktu.

- Tarama sürerken klip: sohbet yarım saatlik bölümlerle okunur (`PART`), her bölümden sonra o ana kadarki en iyiler listeye düşer
  (`_find`, `show_early`). Son 5 dakikadaki anlar bekletilir, çünkü ardından gelen sohbet sıralarını değiştirir. Son seçim erken gösterilenler
  hiç yokmuş gibi yapılır: tutmayan tahmin fazladan klip olur, iyi bir anın yerini almaz. Tek yayının (6 sa 53 dk) kayıtlı sohbetiyle 4 ayarda
  denendi: ilk klip taramanın %13 ile %21'inde geldi, erken gösterilen 46 anın 40'ı son seçimde de vardı, okunan sayfa %5 arttı.

- Örnek yayın (`assets/sample`): 2 dakikalık, bizim yaptığımız bir yayın (26 Aralık 2026). Oyun ve yayıncı 3 boyutlu çizim, ses yapay,
  sohbet uydurma. Gerçek kimse, oyun ya da kanal görünmez, bu yüzden izin gerekmez. Sohbeti ve sözleri yanında gelir: model indirmeden ve
  internetsiz çalışır. Yalnızca hiç yayın yokken önerilir.
- Anlar arasındaki en az süre 90 sn; 4,5 dakikadan kısa videoda 60 sn'ye kadar iner, yoksa kısa videodan tek an çıkıyordu.

- "Telifli olabilir" (`footage.py`): CLIP her klibin 5 karesine bakar, ortanca 0,70'i geçerse işaret koyar. 24 Aralık 2026'da ölçüldü:
  "geldim da" yayınında TV programlı 12 karenin 11'i bulundu, diğer 57 karede yanlış alarm yok; modelin görmediği dört yayının 80
  karesinde bir doğru (gerçek görüntü) ve bir yanlış (GTA) işaret, tek kareyle. Gerçek 14 klipten yalnızca TV'li olan işaretlendi.
  Yalnızca tek bir TV programıyla denendi. 89 MB, işlemcide kare başına 22 ms. Müziği duymaz.
  `assets/footage.npy` cümlelerin CLIP karşılığıdır, sırasıyla: a screenshot of a television talk show · a TV news broadcast with a
  headline banner · a scene from a movie or a TV series with real actors · a football match on television · a music video · a screenshot
  of a video game · a third person action video game at night · a computer desktop with windows · a chat window on a website · a person
  talking to a webcam in their room · a dark screen · an animated cartoon of a game character · a game menu.
- Klip kontrolü (`review.py`, 26 Aralık 2026): kullanıcı klipleri tek tek izlemek istemiyor. Yayın iki kez dinlenir: an ararken bütün olarak
  (`speech.jsonl`), altyazı için klip klip. İkisi kelime kelime yan yana konur; ayrıştıkları yerde biri yanlıştır. Bulunanlar `clip.problems`
  içindedir: `swear` (küfrü yalnızca ikinci dinleme duydu), `gap` (altyazısız söz), `unsure` (benzerlik 0,70 altı ya da başka alfabe),
  `quiet` (gülen payı 0,30 altı), `page` ve `dark` (`footage.py`), `foreign`, `once` (ikinci dinleme yok).
  İkinci dinlemenin küfür dediği yere benzer bir altyazı düşüyorsa o kelime kendiliğinden biplenir ("götürüş" / "götünü"); iki dinleme de cümle
  içinde büyük harfle yazdıysa isimdir ("Patrick Pich"), dokunulmaz. Sözlükteki isim, büyük harfle yazılınca biplenmez.
  Ölçüm: tek kanalın üç yayınından 40 klip, düzenlenmemiş altyazılarla. Elenen 16 klibin 15'i, seçilen 14 klibin 1'i, kararsız kalınan 10 klibin
  6'sı işaretlendi. Eşikler aynı kliplere bakılarak seçildi ve kararların bir kısmı sohbet tepkisine bakılarak verilmişti: yeni yayında başarı
  daha düşük çıkabilir. İki dinleme aynı modeldir, ikisinin de kaçırdığı küfür görünmez. Müziği duymaz.
- `page`: tarayıcıda izlenen TikTok, CLIP'e televizyon gibi değil web sayfası ya da çizgi film gibi görünür. Üç cümlenin payı 0,27'yi geçerse
  işaret. Ölçülen 5 işaretli klip 0,32 ve üstü, diğer 35 klip 0,22 ve altı. `dark`: kamera dışındaki ortanca parlaklık 25'in altında
  (işaretliler 22 ve altı, diğerleri 28 ve üstü).
- "Sorunsuz klipleri kendisi hazırlasın" (`auto`) kapalı gelir. Açıkken hiçbir şey bulunmayan klip beğenilmiş sayılır ve videosu çıkar; bu,
  `talk_share` için yayıncının kararı sayılmaz. İkinci dinleme olmadan (NVIDIA kartı yoksa) hiçbir klip kendiliğinden hazırlanmaz.
- Kanal takibi (`follow.py`): ClipChaser açıkken 30 dakikada bir tek kanala bakar. Takip başladıktan sonra çıkan ve 10 dakikadır bitmiş
  yayınları tarar (Twitch süren yayını da listeler), bir seferde en çok 3.
- Yer açma: elenen kliplerin videosu silinir, klip listede kalır. Silinseydi yeni tarama aynı anı geri getirirdi.
- Telif: ClipChaser içeriğin kime ait olduğunu bilemez, klibi kendiliğinden elemez. "Telifli" diye elenen anın 10 dakika yakınındaki
  karar verilmemiş kliplerde uyarı çıkar (`web/src/lib/rights.ts`), Paylaş sekmesi önce gizli yüklemeyi hatırlatır.

- YouTube: panel videoyu indirir, açıklamayı kopyalar ve yükleme sayfasını açar. Kendiliğinden yükleme Google API anahtarı ister;
  "hesap yok, API anahtarı yok" sözü bozulmasın diye yapılmadı (kullanıcı kararı, 24 Aralık 2026).

## Klip düzenlemesi (`edit`)

- `hide`: yayının 1920x1080 ölçüsünde en çok 5 kutu, klip boyunca sabit. 48 piksel tek noktaya iner, yazı geri getirilemez.
  Önizleme (`stage.ts`) ve çıktı (`render.py`) aynı sayıyı kullanır.

- `style`, `censor`, `hook_style`: `null` ise profildeki ayar geçerlidir. Bu yüzden genel stil değişince eski klipler de değişir.
- `cuts`: ortadan çıkarılan `[a, b]` aralıkları, kaynak videonun saniyesiyle. Altyazı hep kaynak saniyesinde tutulur;
  çıktı zamanına `kept_parts` ve `output_time` çevirir. Panelde aynısı `web/src/lib/cuts.ts` içindedir, birlikte değişmeli.
- `hook_on: false` açılış yazısını ve sesini kapatır, yazı silinmez. Sesler gerçek kayıttır, hepsi CC0 (`assets/sounds/CREDITS.md`). Formülle üretilenler kullanıcı kararıyla atıldı (24 Aralık 2026).
  Beş ses var: whoosh, whoosh + vuruş, bas vuruş, pop, bildirim. Freesound'da en çok indirilen CC0 sesler arasından seçildi, vuruş ilk 0,2 sn'de gelir (test eder).
- Kapanış kartı (26 Aralık 2026): kart, yazılar ve logo aynı eğriyle birlikte gelir, buton iki durumda da aynı genişliktedir. Önceki kartta logo sonradan beliriyor, buton tıklanınca genişliyordu. Tık ve zil, Freesound'un çok indirilen CC0 kayıtlarıdır; zil, abone olunca değil zile basılınca çalar ve orada tık sesi yoktur.
  Bas vuruşa 300 Hz üstü bir vuruş eklendi: telefon hoparlörü yalnız bası çalamaz.
- Kapak (`cover.py`, 26 Aralık 2026): her videoyla birlikte hazırlanır, hazırlanamazsa video yine çıkar. Yayıncı klibin kendi kamerasından gelir ve kesilmez: o günkü kıyafeti ve odası görünür. Kamera yoksa yayının başka klibinden, yayında hiç yoksa kanalın kameralı en yeni yayınından alınır (23 Aralık yayınında kamera hiç açılmamıştı).
  Üç tip (`split`, `card`, `close`) ve iki renk sırayla gelir, yan yana kapaklar birbirine benzemesin. `front` (GrabCut ile kesilmiş fotoğraf, ek model inmez) elle seçilir; kesik omuzlar yapmacık duruyor. Kimse yoksa `scene`.
  Kamera kutusunda bazen masaüstü olur ve ikonlar yüz sanılır: klibin olağan kamera görüntüsüne benzemeyen kare atılır (`ALIKE`, 12 klipte ölçüldü). Yayında tam ekran kamera aramak denendi: üç yayından birinde vardı ve 2-3 dakika sürdü, eklenmedi.
  Seçim `clip.cover` içinde: `kind`, `text`, `colour`, `y`, `face`, `look`, `at`. Boş olanı program seçer. Klip değişirse kapak istenince yenilenir (`cover_revision`).
- Ekran kartı varsa altyazı kesit iner inmez çıkarılır, yoksa beğenince ya da editör açılınca. Bu, yayıncının düzenlemesi sayılmaz (`revision` artmaz).
- Önizleme (`components/stage.tsx`) bitmiş videoyla aynı görünür ve duyulur: altyazı, açılış yazısı ve sesi, sansür bibi. Kapanış kartı yalnızca hazır videoda.
- Yüklenen açılış sesinin başındaki sessizlik atılır. Üçüncü taraf sesleri (Discord vb.) repoya girmez, herkes kendi dosyasını yükler.
- Altyazı zamanı: Whisper duraklamadan sonraki ilk kelimeyi ortalama 0,25 sn, en kötü 0,8 sn erken başlatıyordu. `on_voice` başlangıcı
  sesin gerçekten yükseldiği yere taşır. Kelime saatleri bilinen yapay Türkçe konuşmada (8 karışım, 137 cümle başı, yarıdan çoğu gürültülü)
  0,12 sn'den fazla kayan 99'dan 10'a indi. Gerçek yayında kelime saatleri bilinmediği için aynı ölçüm yapılmadı.
- İndirilen kesit 0. saniyeden geç başlayabilir (1,7 sn görüldü): tarayıcı bu boşluğu bekler, ffmpeg atlar, önizlemede altyazı kayar.
  `from_zero` dosyayı sıfırdan başlatır.
- Kelime doğruluğu: 7 klip, 513 kelime, elle düzeltilmiş metne göre hata %29. VAD payı, eşik, ses dengeleme ve tekrar cezası denendi,
  hiçbiri belirgin iyileştirmedi. `large-v3` (3 GB) denenmedi; yayıncı modeli Ayarlar'dan kendisi indirip seçer (`models.py`).
- Whisper küfrü "s**tik" diye yıldızlayınca bip onu bulamıyordu. Yıldızlı jetonlar yasaklandı (`speech._masks`): aynı 7 klipte hata %29,8'den %26,1'e indi, süre aynı.
  Kalan hatanın bir kısmı, elle silinmiş arka plan konuşmalarıdır.
- Kelimeleri Whisper'a önceden vermek (`hotwords`) kötüleştirdi: isimlerle %36,8, küfürlerle %47,8. `beam_size=10` da kötü (%39,2).
  Bu yüzden sözlük (`spelling.py`) yazıdan sonra düzeltir. Benzerlik yalnızca büyük harfle yazılmış isimlerde aranır.
- Eleme sebebi (`reason`) sonraki taramada adayların ne kadarının konuşmadan geleceğini değiştirir (`moments.talk_share`, %30 ile %70 arası). Telif ve yarım kalma bu orana sayılmaz.
- Paylaşım metni panelde yazılır (`lib/openings.ts`): başlık önerileri klibin kendi cümleleri, açıklama kanal, yayın adı ve kanal linki.
  Yayının linki konmaz, kayıt birkaç hafta sonra silinir. `description: null` hazır metin demektir, `""` yayıncının boş bıraktığı.
  `share_text` (profil) her açıklamanın sonuna eklenir.
- Altyazı görünümleri: hareketler `captions.py` (`moving`, `spoken`) ile `web/src/lib/stage.ts` (`wordNow`, `subtitles`) içinde aynı sayılarla
  yazılıdır, birlikte değişmeli. 10 görünüm 8 anda karşılaştırıldı, yazı yeri 1080 px'lik karede yaklaşık 10 px içinde aynı.
  ASS yazı boyu satırın tamamıdır (usWinAscent + usWinDescent), tarayıcınınki em. Oranı her font için `fonts.py` dosyadan okur, panel `/api/fonts`'tan alır.
- Yazı tipleri: 7 hazır font (OFL) ve yayıncının kendi TTF/OTF dosyaları (`DATA/fonts`). Silinen font Montserrat Black'e döner.
  Testler libass'ın her fontu gerçekten seçtiğini ffmpeg günlüğünden denetler.
- `pace` bütün hareket sürelerini, `strength` büyüme ve kayma miktarını çarpar. İkisi de `captions.py` ve `stage.ts` içinde aynı yerlerde geçer.
- Panelde tek oynatıcı vardır (`components/player.tsx`). Tarayıcının kendi video düğmeleri kullanılmaz.
- Açılış önerileri klibin kendi cümleleridir (`web/src/lib/openings.ts`): soru, sayı ve özel ad öne çıkar, sansürlü kelime geçen atlanır.
- Kelimedeki `censor`: `true`/`false` listeyi ezer, `null` listeye bırakır. Klipte sansür kapalıysa hiçbiri uygulanmaz.
- Sansür listesi: `captions.py` içindeki hazır liste, eksi `censor_allowed`, artı `censor_words`. Sondaki `*` önek demektir.
- Yeni sürüm, kaynak kesiti kopyalamaz; aynı diskte sabit bağ (hard link) kurar.

- "Sessizlikleri çıkar": iki kelime arasında 1,5 sn'den uzun boşluk, iki yanda 0,3 sn pay. Son kelimeden sonrası kalır (tepki).
  Elle kurgulanan bir partide 11 ara kesimin 6'sı tamamen konuşmasızdı.

- "Karanlık sahneyi aydınlat": x + a·x·(1−x), iki kez. Önizleme aynı işi tuvalde "screen" karışımıyla yapar (her tarayıcıda var).
- Klip indirirken bağlantı koparsa ffmpeg 15 sn sonra bırakır, 5 ve 20 sn arayla iki kez daha denenir.
  Önceden zaman aşımı yoktu: gerçek bir kopmada kuyruk 23 dakika bekledi, iki klip "video okunamadı" ile kaldı.

## Kurulum

- Başlatıcılar `uv` indirir; sürümler `engine/uv.lock` ile sabit. Python, önbellek ve uv ClipChaser klasöründe durur.
- ffmpeg `imageio-ffmpeg` paketinden gelir (sistemdeki sürüme bakılmaz); ffprobe yerine PyAV kullanılır.
- NVIDIA kütüphaneleri (~2 GB) `gpu` ekidir, yalnızca `nvidia-smi` bulunursa kurulur.
- Derlenmiş panel repoya girmez; `pack.py` onu zip'e koyar.
- "Güncelle" düğmesi yt-dlp'yi hemen kurar ve kilit dosyasına yazar, sonraki açılışta etkili olur.
- Windows'ta siyah pencere yok (kullanıcı kararı, 24 Aralık 2026: "cmd güven vermiyor"). Kısayol `pythonw -m clipchaser --app` çalıştırır,
  panel kendi penceremizde açılır (`window.py`, pywebview + WebView2, 4 MB). Üst çubuk ve küçült/kapla/kapat düğmeleri sayfanın parçasıdır
  (`window-bar.tsx`; kullanıcı kararı, 24 Aralık 2026: "kapatma tuşu bizim penceremiz içinde olsun"). Windows çerçevesi durur: kenardan
  boyutlandırma, yapıştırma ve gölge ondan gelir. Pencere ayrı programdır, kapanınca tarama sürer. WebView2 yoksa Edge ya da Chrome'un
  `--app` penceresi açılır. Electron/Tauri eklenmedi: 100 MB ve ikinci bir derleme ister.
- Pencere kapanınca, süren iş yoksa 20 sn sonra kapanır (`end_alone`). Açılmazsa ileti kutusu çıkar, ayrıntı veri klasöründeki `clipchaser.log`'da.
- Yeni sürüm (`updates.py`; kullanıcı kararı, 27 Aralık 2026: "her zaman kurulum ekranı çıkmasın", "hızlıca güncellensin"): en çok 6 saatte bir
  GitHub'daki son sürüme bakılır. Zip (~16 MB) arka planda iner, SHA-256 ile karşılaştırılır, `.uv/next` içinde açılır. Parçalar orada hazırlanır:
  uv önbelleği ortaktır, bu yüzden yalnızca değişen parça iner. Yeni sürüm orada bir kez yüklenebiliyorsa "hazır" olur, yüklenemiyorsa hiç kurulmaz.
- Hazır sürümü zip'teki `update.exe` kurar (aynı `.iss`, `/DUpdate`), ekran göstermeden: düğmeyle, ClipChaser kapanınca ya da arka planda 10 dakika
  boş durunca. Süren iş varken başlamaz. Ayarlar'dan kapatılabilir (`auto_update`); o zaman yalnızca haber verir.
  Yalnızca kurulum programıyla kurulan kopya kendini yeniler; zip ya da kaynak kopyada düğme indirme sayfasını açar.
- Yarıda kalan güncelleme `update-failed.txt` bırakır ve o sürüm kendiliğinden bir daha denenmez. `setup.log` neyin olduğunu, `setup.code` hata kodunu saklar,
  ikisi de Sorun bildir raporuna girer. Parçaları eksik kalan kurulum, ClipChaser açılınca bir kez kendiliğinden tamamlanır (`repair`).
- `ClipChaser-Setup.exe` ilk kurulum içindir ve 1.2.1-1.2.4 kopyaları güncellemeyi onunla yapar (`/SILENT /REOPEN=1`): bu anahtarlar kaldırılamaz.
  `installer/check_old.ps1` her sürümde gerçek 1.2.2'den geçişi dener.
- Kurulum programında `RedirectionGuard=no` durur. Koruma açıkken uv, Python'a giden klasör bağlantısını açamıyordu (os error 448) ve kurulum
  "Kalan parçalar inmedi" diye yarıda kalıyordu (27 Aralık 2026). CI bunu görmüyordu, çünkü makinesinde
  hazır Python var ve uv kendi Python'ını indirmiyordu. `installer/check_user.ps1` Python'sız ve yönetici izni olmadan kurar.
- Hazır güncelleme aracı (Velopack, MSIX) alınmadı: Python parçaları zaten ayrı ayrı iniyor, geçiş ise kurulu kopyaları koparırdı.
- Sürüm numarası (kullanıcı kararı, 27 Aralık 2026): küçük işler son haneyi artırır (1.2.1), orta hane yalnızca büyük bir özellikte artar.
- Bozuk ya da daha yeni bir sürümden kalma `profile.json` programı durdurmaz: okunamayan alan varsayılana döner, eski dosya `profile.broken.json` olur.
- Klip indirmeden ve video hazırlamadan önce 1 GB boş yer aranır. İş sürerken Windows uykuya geçmez, ekran kapanabilir.
- "Hepsini indir" dosyaları motor kopyalar (`İndirilenler/ClipChaser/<yayın>`): pencere her indirmede yer sorar.
- Kaldırma programı veri klasörünü sorar, varsayılan cevap Hayır. `CLIPCHASER_DATA` ile seçilen klasöre hiç dokunmaz.
- Bilgisayarla açılma (`startup.py`; kullanıcı kararı, 27 Aralık 2026: "kullanıcıya sorsun"): ilk açılışta ya da ana sayfada bir kez sorulur, kapalı gelir.
  Açıksa pencere kapanınca da çalışır, bu yüzden saatin yanında simgesi durur (`tray.py`). Arka planda boşta duran ClipChaser, kurulum ve
  kaldırma programı isteyince kapanır (`/api/quit`); panel açıkken ya da iş sürerken kapanmaz.
- Veriyi taşımak (`place.py`): her şey seçilen yerdeki `ClipChaser` klasörüne kopyalanır, program oradan yeniden başlar, eski kopya ancak o zaman silinir.
  Seçilen yer, alışılmış klasördeki `location.txt`'te durur. Orada zaten ClipChaser yayınları varsa taşıma yapılmaz, onlar açılır. Seçilen klasör
  bulunamazsa (disk takılı değil) program boş başlamaz, bunu söyler. `CLIPCHASER_DATA` verilmişse taşıma kapalıdır.
- Sorun bildir (`report.py`): rapor yalnızca metindir, kullanıcı görür ve kendi e-posta programıyla yollar. Kullanıcı adı ve linkler çıkarılır.
  Beklenmeyen her hatanın yanında "Sorun bildir" durur, rapor o hatanın koduyla açılır.
- Yayınlama kendiliğindendir (kullanıcı kararı, 27 Aralık 2026): `__init__.py`'deki numara değişip main'e girince, testler geçerse CI etiketi ve sürümü oluşturur.
- Açılışta `uv` çalışmaz, bu yüzden internet gerekmez. Parçaları kurulum programı ya da `ClipChaser.bat` indirir.

## Arayüz kalıbı

| Parça | Kural |
|---|---|
| Yazı | Onest; sayılar `tabular-nums`. Ana başlık 30, sayfa başlığı 24, bölüm 18, gövde 14 px |
| Renk | Nötr koyu zemin, gri yüzeyler. Sarı `#FFD33D` yalnızca seçilen an, kesim çerçevesi ve ana eylem için; anahtar ve kaydırıcı beyaz |
| Yüzey | `bg-card`, mümkünse çerçevesiz; gölge ve gradient yok |
| Köşe | Kart, video ve grafik `rounded-xl`, denetim shadcn varsayılanı; destekleyen tarayıcıda squircle, hap ve daire yuvarlak |
| Denetim | 36 px, küçük 32, ana eylem 44. Basınca 0,97 küçülür |
| Hareket | Sekme göstergesi kayar. Sayfalar View Transitions ile geçer, oynatıcı editörün sahnesine büyür (`stage`). Açılıp kapanan parçalar `Appear` ile 240 ms'de yer açar ve kapanır; liste satırları da sekme değişince böyle girer çıkar. `prefers-reduced-motion` hepsini kapatır |
| Seçim | Az seçenek görselli karo (`ui/tiles.tsx`): ikon ya da gerçek örnek, altında tek kelime. Yalnız ikon yok. Uzun liste (diller) `Select`, tetikleyicinin altında açılır |
| Grafik | Tek seri gri alan; seçilen anlar sarı, oynatıcıdaki klip beyaz çizgi. Klavyeyle gezilir, anlar ekran okuyucuya liste olarak verilir |
| Sayfalar | Ana sayfa (`/`) yalnızca link ister ve ortadadır, Yayınlar (`/yayinlar`) listedir, Videolar (`/videolar`) bitmiş videolardır, Ayarlar (`/ayarlar/<bölüm>`) altı bölümdür. Kullanıcı kararı, 27 Aralık 2026: tek sayfada her şey karışıktı |
| Üst çubuk | `site-header.tsx`: menü ortada, seçili sayfanın zemini kayar, hep üstte durur. Sayfa kayınca 64 pikselden 48'e iner (kendi penceremizde 56'dan 48'e) |
| Sayfa iskeleti | `components/page.tsx`: `Page`, `PageHeader`, `Breadcrumbs`. Yol, üst sayfaları gösterir; sayfanın kendi adı başlıktır |
| Ayar satırı | `components/row.tsx`: `Card`, `Row`, `SwitchRow`. Ayarlarda satır ikonu yok, ikon bölüm menüsündedir. Açıklama en çok bir iki kısa cümle. Yeni ayar uyduğu bölüme, yeni bölüm `pages/settings/index.tsx` içindeki listeye girer |
| Yayın sayfası | Tek büyük oynatıcı ve yanında an listesi. Karar verilince sıradaki yeni ana geçer. Tuşlar: yukarı/aşağı, K, X, E, boşluk |
| Videolar sayfası | Bütün yayınların bitmiş videoları kapaklarıyla. İki sekme: paylaşılacak ve paylaşılan; "Paylaştım" işareti (`shared_at`) videoyu geçirir. Karta basınca `video-dialog.tsx` açılır: video, yanında editördeki Paylaş parçasının aynısı (`share.tsx`). Elle işaretlenir, çünkü program hiçbir siteye yüklemez |
| Editör | Kendi üst çubuğu, ortada sahne, sağda sekmeler, altta film şeridi. Uçları sürüklemek kırpar, ara kesim filmde boşluktur |

Editörün düzeni için Mobbin'de Krea, Canva ve Dropbox ekranlarına bakıldı (23 Aralık 2026).

Eksik bir şey varken basılan düğme cevap verir: ilgili alan titrer, kızarır, ne eksik yazar (`web/src/lib/nudge.ts`).

## Hata mesajı

1. Her hatanın bir kodu (`CC-nnn`), bir metni ve bir sonraki adımı vardır. Liste: `docs/hata-kodlari.md`.
2. Neden bilinmiyorsa metin bilmediğini söyler. İnternet, ancak gerçekten bağlantı koptuysa suçlanır.
3. Kullanıcı suçlanmaz, teknik kelime geçmez, yazdığı kaybolmaz.
4. Hata, olduğu yerde görünür (`ErrorNote`); yeri yoksa bildirim olur (`toastError`). Düz `toast.error` kullanılmaz.
5. Kullanıcının çözemeyeceği hatada "Sorun bildir" vardır. Yanlış link gibi kendi düzeltebileceğinde yoktur.
6. Yeni hata: motorda kısa ad, `i18n.ts`'de iki dilde `err_<ad>`, `errors.ts`'de yeni numara, listede yeni satır. Eski numara yeniden kullanılmaz.

## Güvenlik

Sunucu yalnızca 127.0.0.1'i dinler. `Host` denetlenir (DNS rebinding), yazma isteklerinde `Origin` denetlenir.
ffmpeg yalnızca `https` ağ protokolleriyle uzak liste açar; listeden yerel dosya okunamaz.

## Kullanım sınırı

Araç yalnızca kullanıcının kendi ya da izinli olduğu yayınlar içindir. İlk açılışta bu onaylanmadan panel kullanılamaz (`welcome.tsx`,
profilde `agreed`). Panel İngilizce başlar; aynı pencere dili sorar,
gizliliği anlatır ve bildirim izni ister. Bildirim kapalı gelir, kullanıcı adına hiçbir şey açılmaz.
Metinler hukukçuya gösterilmedi.

Bildirim (`notify.py`) yalnızca Windows'ta. Yayın başlığı PowerShell'e komut olarak değil, ortam değişkeniyle XML olarak gider.
Tıklayınca `clipchaser:` adresi pencereyi açar; adresin içindeki hiçbir şey programa geçmez.

Testler `tests/conftest.py` ile geçici klasörde çalışır, kullanıcının verisine dokunamaz.

Gizlilik sözleri (README ve Ayarlar) `engine/tests/test_privacy.py` ile sınanır. Yeni bir adrese bağlanan özellik eklenirse üç yer birlikte
güncellenir. Panelin başka adresle konuşmasını Content-Security-Policy tarayıcıda da engeller.
