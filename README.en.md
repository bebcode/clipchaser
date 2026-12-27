<div align="center">

<img src="web/public/icon.svg" width="88" alt="">

# ClipChaser

**Drop a stream link. We chase the clips.**

A free, open-source app that finds the moments a Kick or Twitch chat went wild<br>and turns them into vertical clips with captions. It runs on your own computer.<br>For streamers, editors and clip channels with permission.

[**Download for Windows**](../../releases/latest/download/ClipChaser-Setup.exe) · [Website](https://clipchaser.app) · [macOS and Linux](#install) · [Türkçe](README.md)

<img src="docs/images/tour-en.gif" width="800" alt="Opening the sample, picking a clip, writing the opening text and changing the caption style">

<sub>The sample that comes with the app. The five second preparation is cut out.</sub>

</div>

## From stream to vertical

<img src="docs/images/before-after.webp" width="800" alt="Left: the stream. Right: the vertical clip with an opening text and captions">

Left: the original stream. Right: the ClipChaser output, a 1080x1920 MP4 for YouTube Shorts, TikTok and Reels.

## How it works

**1. Stream link.** The link of a past Kick or Twitch stream is enough. No recording or bot to set up beforehand.

**2. Chat analysis.** Message density and the share of laughter are measured to find the moments that stand out. Only those parts are downloaded, not the whole stream.

<img src="docs/images/graph-en.png" width="800" alt="Chat activity over time, with the two chosen moments in yellow">

**3. Editing.** Opening text, ten caption styles, cuts, framing and censoring on one screen, with a live preview.

<img src="docs/images/styles-en.png" width="420" alt="Ten caption styles: pop, slam, growing, soft, fill, typed, neon, boxed, panel, still">

**4. Export.** The clip comes with a cover, title ideas and a description, ready to share.

## Performance

A 1 hour Kick stream takes about **5 minutes** to scan. Clips appear in the list as they are found, before the scan ends.

| Kick stream | First clip | All clips | |
|---|---|---|---|
| 45 minutes | 2.5 min | 3.5 min | measured |
| 1 hour | | 5 min | estimate |
| 3 hours | | 13 min | estimate |
| 4.5 hours | 3.5 min | 19 min | measured |
| 7 hours | | 29 min | estimate |

<sub>Measured on a laptop with an NVIDIA RTX 3050 Ti and the speech model already downloaded. Times vary with your connection and computer.</sub>

Paste the link of a Kick channel to see an estimate next to every stream; the time left is shown during the scan. An interrupted scan continues where it stopped.

## Trust and privacy

| | |
|---|---|
| **Runs locally** | All processing happens on your computer. Your videos are not uploaded to us. |
| **No account** | No sign-up, API key, ads or usage tracking. |
| **No watermark** | Only the channel name is added to the video, and it can be turned off. |
| **Open source** | All of the code can be inspected. |
| **Tested automatically** | Before release, every version is installed on a clean Windows machine, makes a clip and is removed. |

## Features

- **Text-based editing:** correct, censor or cut a word straight from the captions.
- **Profanity filter:** stars in the captions, a beep in the sound. The word list is editable.
- **Blurring:** hide names, phone numbers and messages on the screen.
- **Notifications:** if you want, Windows tells you when a scan is done, also with the window closed.
- **Channel tracking:** new recordings are scanned automatically while ClipChaser is open.
- **Clip check:** marks swear words without a beep, missing or doubtful captions, dark pictures and moments chat did not laugh at. If you want, flawless clips are prepared by themselves. It is an estimate; checking swear words and captions needs an NVIDIA graphics card.
- **Copyright mark:** flags clips that look like TV or film. It is an estimate and does not detect music.
- **Customisation:** your own fonts, sounds, saved looks and dictionary; silence removal; several versions of one moment.

| Source | Analysed by |
|---|---|
| Kick, past streams | Chat |
| Twitch, past streams | Chat |
| Video file on your computer | Loudness |

## Install

**Windows:** download and run [ClipChaser-Setup.exe](../../releases/latest/download/ClipChaser-Setup.exe) (26 MB). No administrator rights needed. ClipChaser opens in its own window. Close it and ClipChaser finishes what it is doing, then ends by itself.

> The setup file is not signed yet, so Windows may show a "protected your PC" warning. If you downloaded it from this page, continue with **More info** and **Run anyway**.

**macOS and Linux:** unzip `ClipChaser-x.y.z.zip` from [Releases](../../releases/latest) and run `./start.sh`. Automated tests pass on both; it has not been tried by real users there yet.

The setup downloads the required components (on macOS and Linux the first start does): about 800 MB on disk, plus 2 GB with an NVIDIA card. The speech model (1.6 GB) comes with the first stream. To try it out, press **Try the sample** on the home page.

## FAQ

- **Is a graphics card required?** No. An NVIDIA card makes captions about 13 times faster: 3 seconds instead of 44 for a one minute clip.
- **A stream does not open.** Kick or Twitch may have changed their site. Update the video downloader in Settings. Subscriber-only streams are not supported.
- **How does it update?** By itself: a new version is downloaded in the background and installed without a setup window when you close ClipChaser. You can turn this off in Settings. (Windows)
- **I see an error code.** The [list of codes](docs/hata-kodlari.md) is in Turkish; **Report a problem** next to the message prepares a report with the code.
- **Which streams can I use?** Only your own, or streams you have permission to use. ClipChaser is not affiliated with Kick or Twitch.

How the files are built and signed, who approves them and what goes online: [code signing policy](docs/code-signing-policy.md).

<details>
<summary><b>Privacy in detail</b></summary>

- No account, no ads, no usage tracking. Your videos, chat logs and settings stay on your computer. Nothing is sent to us.
- The panel opens only from your own computer. Other websites cannot read it or show it inside themselves.
- It connects to the internet for the stream and its chat (Kick, Twitch), the speech and picture models (Hugging Face), its own parts (Astral, PyPI, GitHub) and to look for and download a new version (GitHub). Those sites see your IP address, as when you visit them.
- It reads chat messages without the names of the viewers. When a scan is done, their account numbers are replaced by a counter. The text of the messages stays until you delete the stream.
- Deleting a stream deletes its video, chat and clips. A file that is in use is deleted at the next start.
- To remove everything, uninstall ClipChaser in Windows Settings (or delete its folder if you used the zip), then delete the data folder shown under **Settings > Storage** in ClipChaser. Your clips are in there, so uninstalling does not touch it. Delete speech models in Settings first; the one in use stays in `.cache/huggingface/hub`.

</details>

<details>
<summary><b>Development</b></summary>

You need [uv](https://docs.astral.sh/uv/), Node 22+ and [pnpm](https://pnpm.io/installation).

```
cd web && pnpm install && pnpm build     # the engine serves this build
cd engine && uv run clipchaser              # add --extra gpu for an NVIDIA card
cd engine && uv run pytest
cd web && pnpm dev                       # live panel, with the engine running
python pack.py                           # dist/ClipChaser-x.y.z.zip
```

Pushing a tag such as `v0.1.0` tests, builds and publishes the zip and the Windows installer (`installer/clipchaser.iss`) through GitHub Actions. CI installs, starts and removes it on a clean Windows.

`engine/` is Python (FastAPI, SQLite, faster-whisper, OpenCV, ffmpeg). `web/` is React, Vite, Tailwind and shadcn/ui. Design decisions and measurements are in [docs/design.md](docs/design.md) (Turkish).

</details>

## License

[AGPL-3.0](LICENSE), Copyright (C) 2026 BEBCODE. You may use, change and share it. If you share a changed version or offer it over the internet, you must give its source under the same license. The name and logo of ClipChaser are not part of the license. The sample stream was made for ClipChaser: the game and the streamer are drawings, the voice is synthetic. The fonts in `engine/clipchaser/assets` are under the SIL Open Font License, the sounds are CC0 ([credits](engine/clipchaser/assets/sounds/CREDITS.md)).
