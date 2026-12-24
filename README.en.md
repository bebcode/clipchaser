<div align="center">

<img src="web/public/icon.svg" width="88" alt="">

# ClipChaser

**Drop a stream link. We chase the clips.**

A free, open-source app that finds the moments a Kick or Twitch chat went wild<br>and turns them into vertical clips with captions. It runs on your own computer.<br>For streamers, editors and clip channels with permission.

[**Download for Windows**](../../releases/latest/download/ClipChaser-Setup.exe) · [macOS and Linux](#install) · [Türkçe](README.md)

<img src="docs/images/tour-en.gif" width="800" alt="Opening the sample, picking a clip, writing the opening text and changing the caption style">

<sub>The sample that comes with the app. The five seconds it takes to prepare are cut out.</sub>

</div>

## From stream to Short

<img src="docs/images/before-after.webp" width="800" alt="Left: the stream. Right: the vertical clip with an opening text and captions">

Left: the stream. Right: what ClipChaser made of it, ready for YouTube Shorts, TikTok and Reels (1080x1920 MP4).

## How it works

**1. Paste the link of a finished stream.** Nothing to record, no bot, no need to be live.

**2. The chat picks the moments.** ClipChaser reads the chat of the stream, on Kick too, and takes the parts where people wrote and laughed most. Only those parts are downloaded.

<img src="docs/images/graph-en.png" width="800" alt="Chat activity over time, with the two chosen moments in yellow">

**3. Make it yours.** Keep or skip each clip, write the opening text, choose one of ten caption styles, cut, censor. You see the result while you edit.

<img src="docs/images/styles-en.png" width="420" alt="Ten caption styles: pop, slam, growing, soft, fill, typed, neon, boxed, panel, still">

**4. Download.** Title ideas and a description are ready to copy.

## Why you can trust it

| | |
|---|---|
| **Your videos stay with you** | Everything is made on your computer. Nothing is uploaded to us, there is no server of ours. |
| **No account, no ads, no tracking** | You do not sign in, and you do not need an API key. |
| **No watermark of ours** | Only your own channel name, and you can turn that off. |
| **Open source** | Anyone can read the code. |
| **Tried before every release** | An empty Windows computer installs it, makes a clip and removes it again, automatically. |

## What else it does

- **Edit by word:** click a word in the captions to fix it, censor it or cut it out of the video.
- **Swear words:** stars in the captions, a beep in the sound. The list is yours to change.
- **Hide things:** blur a name, a phone number or a message on the screen.
- **Follow your channel:** while ClipChaser is open, a new recording is scanned by itself.
- **Copyright mark:** clips that look like TV or a film are marked. It is a guess and it does not hear music; you decide.
- **More:** your own fonts, sounds, saved looks and dictionary, cutting silent parts, several versions of one moment.

| Works with | |
|---|---|
| Kick, past streams | by chat |
| Twitch, past streams | by chat |
| Video file from your computer | by loudness |

## Install

**Windows:** download [ClipChaser-Setup.exe](../../releases/latest/download/ClipChaser-Setup.exe) (32 MB) and double-click it. It does not ask for administrator rights.

> The file is not signed yet, so Windows may say it "protected your PC". If you got it from this page, choose **More info**, then **Run anyway**.

**macOS and Linux:** download `ClipChaser-x.y.z.zip` from [Releases](../../releases/latest), unzip it and run `./start.sh`. The tests pass on both, but no one has used it there yet.

The first start downloads the rest: about 700 MB on disk, 2 GB more with an NVIDIA card. The speech model (1.6 GB) comes with your first stream. Then press **Try the sample**, or paste a link.

## Good to know

- **How long does it take?** A 45 minute Kick stream gave its first clip after 2.5 minutes and all six after 3.5 minutes, on a laptop with an NVIDIA card. By calculation, 7 hours take about 26 minutes. You can close ClipChaser and continue later.
- **Do I need a graphics card?** No. An NVIDIA card makes captions about 13 times faster: 3 seconds instead of 44 for a one minute clip.
- **A stream does not open?** Kick and Twitch change their sites. Update the video downloader in Settings first. Subscriber-only streams are not supported.
- **Only use your own streams, or streams you have permission to use.** ClipChaser is not made by Kick or Twitch.

<details>
<summary><b>Privacy in detail</b></summary>

- No account, no ads, no usage tracking. Your videos, chat logs and settings stay on your computer. Nothing is sent to us.
- The panel opens only from your own computer. Other websites cannot read it or show it inside themselves.
- It connects to the internet for the stream and its chat (Kick, Twitch), the speech and picture models (Hugging Face) and its own parts (Astral, PyPI, GitHub). Those sites see your IP address, as when you visit them.
- It reads chat messages without the names of the viewers. When a scan is done, their account numbers are replaced by a counter. The text of the messages stays until you delete the stream.
- Deleting a stream deletes its video, chat and clips. A file that is in use is deleted at the next start.
- To remove everything, uninstall ClipChaser in Windows Settings (or delete its folder if you used the zip), then delete the data folder shown under **Free space** in ClipChaser's Settings. Your clips are in there, so uninstalling does not touch it. Delete speech models in Settings first; the one in use stays in `.cache/huggingface/hub`.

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
