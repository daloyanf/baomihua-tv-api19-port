# Filmly TV for Dangbei H1

**[中文](README.md)**

NetEase Filmly TV (网易爆米花 TV) for the Dangbei H1 TV box (Android 4.4.2). The official app requires Android 5.0 or newer. This project provides a build that runs on Android 4.4, along with all patches and build scripts.

The current release, **v1.6.1**, is adapted from official **2.6.27** for Android 4.4 (`main`); the earlier 2.6.22 releases (v1.0.0–v1.5.2) live on the `legacy/2.6.22-api19` branch.

## Screenshots

Dangbei H1 screenshots (taken on v1.5.2; the UI is unchanged).

| | |
| :---: | :---: |
| ![Home](docs/screenshots/home.jpg)<br>Home | ![TV series list](docs/screenshots/tv-list.jpg)<br>TV series list |
| ![Detail page](docs/screenshots/detail.jpg)<br>Detail page | ![Playback panel](docs/screenshots/player-panel.jpg)<br>Playback panel |
| ![Audio track switching](docs/screenshots/audio-track.jpg)<br>Audio track switching | |

## Overview

| Item | Details |
| :--- | :--- |
| Latest release | v1.6.1 (2026-12-19) · [Releases](https://github.com/daloyanf/filmly-tv-dangbei-h1/releases/latest) |
| Target device | Dangbei H1 (HiSilicon Hi3798MV310 / 1GB RAM / Android 4.4.2) |
| Upstream version | Official Filmly TV v2.6.27 (`com.netease.filmlytv`) |
| Scope | Adapted and tested on the Dangbei H1 only; other Android 4.4 devices are untested |

> v1.6.0 is based on official 2.6.27. It re-applies all API19 adaptations from v1.0.0–v1.5.2 and fixes videos on Tianyi Cloud (189) failing to play, multi-minute stalls when seeking on HTTP/1.1 sources, the season popup, remaining `RippleDrawable` references, and crashes in the "cache size" and "external storage" settings pages. On a real H1 (2026-12-18~19) it was verified for launch, home, detail, playback and the options panel, the season popup, search/input pages, start/seek/resume on Tianyi Cloud and Quark sources, and those two settings pages. The remaining items rely on the full v1.5.2 device testing and await re-verification.
>
> v1.6.1 removes the leftover legacy 38px framework title bar on Android 4.4 (`android:windowNoTitle=true` added to `Theme.Filmly`): this fixes the duplicated white "网易爆米花" at the top-left of the home screen, the side black bars on 16:9 playback, and the extra bar at the top when paused.

## Feature status

Verified on a Dangbei H1:

| Feature | Status | Notes |
| :--- | :---: | :--- |
| QR code sign-in | ✅ | |
| Library, poster wall, episode selection | ✅ | Includes resume playback |
| Detail page, season selection | ✅ | |
| H.264 1080p playback | ✅ | Hardware decoding, about 10% CPU |
| Audio output and volume | ✅ | |
| Audio track and playback speed switching | ✅ | |
| Quality / subtitle / audio track panel | ✅ | Navigable with the remote |
| Settings | ✅ | Some toggles verified; the "cache size" and "external storage" pages work |
| Tianyi Cloud (189) and Quark playback | ✅ | Start, seek and resume verified at v1.6.0; the Tianyi test titles are 4K, so the picture is subject to the limitation below |
| Remote-control navigation | ✅ | |

Not verified: HEVC / H.265 playback, subtitle switching, switching to a quality other than "original", and the remaining settings.

## Known limitations

- **4K video shows a black picture.** The chip decodes up to 1080p only. If the source supports transcoding, switch quality to 1080p during playback.
- **Quality is limited to "original"** for sources mounted over WebDAV or Quark, which offer no transcoding.
- **Fast repeated presses of "down" on the home page** may not land where expected. Normal-speed presses are unaffected.

## Installation

1. Download `baomihua-tv-2.6.27-api19-1.6.1.apk` from [Releases](https://github.com/daloyanf/filmly-tv-dangbei-h1/releases/latest). Checksums are in [`release/SHA256SUMS`](release/SHA256SUMS).
2. Copy it to the box on a USB drive, or run:

   ```bash
   adb install -r baomihua-tv-2.6.27-api19-1.6.1.apk
   ```

**Uninstall first in these cases, or installation will fail:**

- The official app is installed (different signature).
- A port build of v1.5.0 or older is installed (the signing certificate changed in v1.5.1).

```bash
adb uninstall com.netease.filmlytv
adb install baomihua-tv-2.6.27-api19-1.6.1.apk
```

Uninstalling removes the sign-in state and cache, so you will need to sign in again. Builds from v1.5.1 onward can be installed over each other.

## Usage

1. Open the app and sign in by scanning the QR code with the Filmly mobile app.
2. During playback, press "down" to open the quality / subtitle / audio track panel. Select with the direction keys and confirm with "OK".

## Version history

| Version | Date | Main changes |
| :--- | :--- | :--- |
| v1.6.1 | 2026-12-19 | Removed the leftover legacy title bar on Android 4.4: fixes the duplicated white "网易爆米花" at the top-left of the home screen, the side black bars on 16:9 playback, and the extra bar at the top when paused (`android:windowNoTitle=true` added to `Theme.Filmly`) |
| v1.6.0 | 2026-12-19 | Adapted official 2.6.27 for Android 4.4 again: fixed the season popup, remaining RippleDrawable references, settings page crashes, and Tianyi Cloud (189) videos failing to play (94 missing root certificates added; HTTP/1.1 seek stalls removed) |

Earlier 2.6.22 releases (v1.5.2 and older) are on the local `legacy/2.6.22-api19` branch; see the release notes on that branch for their history. Details for v1.6.1 are in [`release/README.md`](release/README.md) (Chinese).

## Repository layout

```
patches/upstream-2.6.27/   All patches and the one-command build script (build.sh)
docs/                      Build steps, native library notes, troubleshooting, protocol
release/                   Release notes and checksums
tools/                     Check and debug tools
```

The repository does not include the official APK or any finished build. See [`docs/build.md`](docs/build.md) for build instructions (it also needs a local copy of the v1.5.2 APK for the official VLC libs and legacy shims).

## Project nature

This is an unofficial hobby project, not affiliated with NetEase or Dangbei. All work was done by AI; people operated the device, reported what they saw and accepted the results.

## Disclaimer

1. This project is provided for learning, research and technical exchange only. Please support the official software and licensed content.
2. NetEase Filmly TV, its trademarks and its software copyright belong to NetEase. Dangbei and H1 trademarks belong to Dangbei.
3. This repository does not distribute the official APK. You must obtain it yourself.
4. The project is provided "as is", without warranty of any kind, express or implied, including merchantability, fitness for a particular purpose and non-infringement.
5. You assume all risks and losses arising from using, modifying or building this project, including device damage, data loss and account issues. The authors are not liable.
6. If this project infringes on your rights, contact the author and the issue will be addressed promptly.

## License

[MIT](LICENSE)

## Star History

<a href="https://www.star-history.com/?repos=daloyanf%2Ffilmly-tv-dangbei-h1&type=date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=daloyanf/filmly-tv-dangbei-h1&type=date&theme=dark&legend=top-left" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=daloyanf/filmly-tv-dangbei-h1&type=date&legend=top-left" />
    <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=daloyanf/filmly-tv-dangbei-h1&type=date" />
  </picture>
</a>
