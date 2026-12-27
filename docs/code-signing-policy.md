# Code signing policy

`ClipChaser-Setup.exe` is not signed yet. We plan to apply for free code signing by [SignPath.io](https://about.signpath.io/), with a certificate by
[SignPath Foundation](https://signpath.org/), when more people use ClipChaser. This page will say so when that changes.

*Türkçe: Kurulum dosyası henüz imzalı değil. Kullanıcı sayısı artınca SignPath'e ücretsiz imza için başvuracağız.*

## Where the files come from

- Every release is built from this repository by [GitHub Actions](../.github/workflows/ci.yml), never on somebody's computer.
- A release comes out only after the tests have passed on Windows, macOS and Linux and the setup has been installed, updated and removed on Windows.
- Only what is built from our own source is meant to be signed: `ClipChaser-Setup.exe` and the updater inside the zip. Files of other projects, such as `uv.exe`, keep their own signatures.
- GitHub shows the SHA-256 of every file on the [release page](https://github.com/bebcode/clipchaser/releases).

## Roles

| Role | Who |
|---|---|
| Authors and reviewers | [Burak Emre Baştürk](https://github.com/burakemrebasturk) (BEBCODE) |
| Approver of each signed release | [Burak Emre Baştürk](https://github.com/burakemrebasturk) (BEBCODE) |

Changes from other people are reviewed before they are merged.

## Privacy

ClipChaser has no account, no ads and no usage tracking. Videos, chat logs and settings stay on your computer, and nothing is sent to us.
It connects to these services:

| Service | When | How to avoid it |
|---|---|---|
| Kick, Twitch | You add a stream or a channel. If you follow a channel, it also looks for new streams | Use a video file, stop following |
| Hugging Face | A speech or picture model is downloaded | |
| GitHub | It looks for a new version while it is open, and downloads it | Turn off **Settings > App > Update by itself**: it still looks, but downloads nothing by itself |
| Astral, PyPI, GitHub | The setup and updates download Python and libraries | |

These services see your IP address, as when you visit them in a browser. Their privacy policies:
[Kick](https://kick.com/privacy-policy), [Twitch](https://www.twitch.tv/p/legal/privacy-notice/), [Hugging Face](https://huggingface.co/privacy),
[GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement), [PyPI](https://policies.python.org/pypi.org/Privacy-Notice/).

A problem report is only text. You see it first and send it with your own e-mail program.

## Contact

Something wrong with a file, or a question: info@bebcode.com
