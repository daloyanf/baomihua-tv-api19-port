# Filmly TV for Dangbei H1

**[中文](README.md)**

NetEase Filmly TV (网易爆米花 TV) for the Dangbei H1 TV box (Android 4.4.2). The official app requires Android 5.0 or newer. This project provides a build that runs on Android 4.4, along with all patches and build scripts.

## Screenshots

Screens below are v1.5.2 running on a Dangbei H1.

| | |
| :---: | :---: |
| ![Home](docs/screenshots/home.jpg)<br>Home | ![TV series list](docs/screenshots/tv-list.jpg)<br>TV series list |
| ![Detail page](docs/screenshots/detail.jpg)<br>Detail page | ![Playback panel](docs/screenshots/player-panel.jpg)<br>Playback panel |
| ![Audio track switching](docs/screenshots/audio-track.jpg)<br>Audio track switching | |

## Overview

| Item | Details |
| :--- | :--- |
| Latest release | v1.5.2 (2026-12-13) · [Releases](https://github.com/daloyanf/filmly-tv-dangbei-h1/releases/latest) |
| Target device | Dangbei H1 (HiSilicon Hi3798MV310 / 1GB RAM / Android 4.4.2) |
| Upstream version | Official Filmly TV v2.6.22 (`com.netease.filmlytv`) |
| Scope | Adapted and tested on the Dangbei H1 only; other Android 4.4 devices are untested |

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
| Settings | ✅ | Some toggles verified |
| Remote-control navigation | ✅ | |

Not verified: HEVC / H.265 playback, subtitle switching, switching to a quality other than "original", and the remaining settings.

## Known limitations

- **4K video shows a black picture.** The chip decodes up to 1080p only. If the source supports transcoding, switch quality to 1080p during playback.
- **Quality is limited to "original"** for sources mounted over WebDAV or Quark, which offer no transcoding.
- **Fast repeated presses of "down" on the home page** may not land where expected. Normal-speed presses are unaffected.
- **Two settings pages** ("cache size" and "external storage") are unfixed and may crash.

## Installation

1. Download `baomihua-tv-2.6.22-api19-1.5.2.apk` from [Releases](https://github.com/daloyanf/filmly-tv-dangbei-h1/releases/latest). Checksums are in [`release/SHA256SUMS`](release/SHA256SUMS).
2. Copy it to the box on a USB drive, or run:

   ```bash
   adb install -r baomihua-tv-2.6.22-api19-1.5.2.apk
   ```

**Uninstall first in these cases, or installation will fail:**

- The official app is installed (different signature).
- A port build of v1.5.0 or older is installed (the signing certificate changed in v1.5.1).

```bash
adb uninstall com.netease.filmlytv
adb install baomihua-tv-2.6.22-api19-1.5.2.apk
```

Uninstalling removes the sign-in state and cache, so you will need to sign in again. Builds from v1.5.1 onward can be installed over each other.

## Usage

1. Open the app and sign in by scanning the QR code with the Filmly mobile app.
2. During playback, press "down" to open the quality / subtitle / audio track panel. Select with the direction keys and confirm with "OK".

## Version history

| Version | Date | Main changes |
| :--- | :--- | :--- |
| v1.5.2 | 2026-12-13 | Fixed text view styles; focus no longer lands on titles |
| v1.5.1 | 2026-12-05 | Fixed the season popup crash and missing toolbar icons; new signing certificate |
| v1.5.0 | 2026-10-27 | Fixed the quality / subtitle / audio track panel |
| v1.4.0 | 2026-10-26 | Switched to the official VLC 3.6.2 engine and enabled hardware decoding |
| v1.3.0 | 2026-10-23 | Fixed artifacts, stuttering and detail page crashes |
| v1.2.0 | 2026-10-22 | Fixed the black screen during playback |
| v1.1.0 | 2026-10-21 | Got playback working |
| v1.0.0 | 2026-10-21 | App installs and starts on Android 4.4 |

See [`release/README.md`](release/README.md) (Chinese) for details.

## Repository layout

```
patches/        Patches and build scripts for each stage
shim/           Source of libcompat.so
docs/           Build steps, compatibility notes, protocol, troubleshooting
tools/          Check and debug tools
experimental/   Trial builds that were not adopted
release/        Release notes and checksums
```

The repository does not include the official APK or any finished build. See [`docs/build.md`](docs/build.md) for build instructions.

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
