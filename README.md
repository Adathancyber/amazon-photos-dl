# amazon-photos-dl

[![Tests](https://github.com/Adathancyber/amazon-photos-dl/actions/workflows/tests.yml/badge.svg)](https://github.com/Adathancyber/amazon-photos-dl/actions/workflows/tests.yml)
![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Linux-lightgrey)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Download your entire Amazon Photos library (every photo and video) to your computer.

Anyone can use it. Whoever runs it signs in with **their own Amazon login**, in Amazon's own sign-in page, and gets only **their own** photos. The tool never sees or stores passwords, and every run needs a fresh sign-in.

```
~/Downloads/Amazon Photos/
├── 2019/
│   ├── 06/IMG_0412.jpg
│   └── 12/VID_0033.mp4
└── 2024/
    └── 07/IMG_1234.heic
```

---

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Options](#options)
- [How sign-in works](#how-sign-in-works)
- [Privacy and safety](#privacy-and-safety)
- [Documentation](#documentation)
- [Disclaimer](#disclaimer)

## Features

- **Complete backup:** downloads every photo and video in the account, including very large libraries.
- **Sign-in on Amazon's own page:** supports 2-step verification, CAPTCHAs and passkeys, because you sign in exactly as you would on the website.
- **No stored credentials:** the browser profile used to sign in is temporary and deleted straight after.
- **Tidy output:** files are sorted into `YYYY/MM` folders by date taken, and each file's modified date is set to that date.
- **Resumable:** re-runs only fetch new items, and an interrupted run continues where it stopped.
- **Verified:** every file is checked against Amazon's MD5 checksum and written atomically, so you never get half-written files.
- **Resilient:** it retries network errors, rate limits and server errors with backoff.
- **Dry-run mode:** see what would be downloaded before committing.

## Requirements

| | |
|---|---|
| OS | macOS 12+ or a modern Linux desktop (a headless Linux server works with `--cookies`) |
| Python | 3.9 or newer (`python3 --version`) |
| Disk | Enough free space for your library. Amazon shows your usage under *Account → Storage* |

On a Mac without Python, run `xcode-select --install` first.

## Installation

```bash
git clone https://github.com/Adathancyber/amazon-photos-dl.git
cd amazon-photos-dl
./install.sh
```

`install.sh` creates a private Python environment in `.venv`, installs the two dependencies (`requests` and `playwright`) and the Chromium browser used for sign-in, and creates the `./amazon-photos-dl` launcher. Running it again always gives a clean reinstall.

> **macOS:** Terminal needs permission to write to Downloads. If you see `Operation not permitted`, see [Troubleshooting](docs/troubleshooting.md#operation-not-permitted-on-macos).

## Quick start

```bash
./amazon-photos-dl -u you@example.com --dry-run    # preview
./amazon-photos-dl -u you@example.com              # download
```

1. A Chromium window opens on Amazon's sign-in page, with your e-mail filled in.
2. Sign in, including any 2-step code.
3. When your photos appear, the tool continues by itself and the window closes. If it doesn't continue, press **Enter** in Terminal.
4. Progress is printed as files download. When it finishes you'll see a summary.

> Commands run from inside the project folder need the leading `./`. Running `amazon-photos-dl` on its own gives `command not found`. See [Usage](docs/usage.md#run-it-from-anywhere) to set up a shortcut.

## Options

| Option | Default | Meaning |
|---|---|---|
| `-u`, `--user EMAIL` | *(asked)* | Pre-fill your Amazon e-mail or phone on the sign-in page |
| `-d`, `--dest DIR` | `~/Downloads/Amazon Photos` | Where to save files |
| `-r`, `--region` | `uk` | Amazon site the account belongs to: `uk`, `com`, `de`, `fr`, `it`, `es`, `ca`, `jp`, `au`, `in`, `nl`, `se`, `pl`, `mx`, `br` |
| `--only` | `all` | `photos` or `videos` only |
| `--layout` | `date` | `date` = `YYYY/MM` folders; `flat` = everything in one folder |
| `-w`, `--workers N` | `6` | Parallel downloads (1–16) |
| `--dry-run` | off | List what would be downloaded, without downloading |
| `--cookies FILE` | — | Use exported Amazon cookies instead of a browser window (headless servers) |
| `--version` | — | Print the version |

More examples are in [docs/usage.md](docs/usage.md).

## How sign-in works

The tool opens a real Chromium browser with a **brand-new, empty profile** and points it at Amazon Photos. You sign in on Amazon's page, so Amazon handles your password, 2-step codes and any security checks. Once your photos page loads, the tool reads the session cookies from that browser, closes it and **deletes the profile**. The cookies stay in memory only, for the length of the run.

See [docs/how-it-works.md](docs/how-it-works.md) for the full design.

## Privacy and safety

- **Passwords:** never typed into, seen by or stored by this tool.
- **Sessions:** never written to disk, so each run requires a new sign-in.
- **Own uploads only:** searches use `searchContext=customer`, so items shared into your Family Vault by other people are not downloaded.
- **Folder ownership:** a download folder is tied to the first account that uses it. If a different account points at the same folder, the tool stops rather than mixing two libraries.
- **Private folders:** download folders are created with `0700` permissions.
- **Read-only:** the tool never modifies or deletes anything in your Amazon account.

To report a security issue, see [SECURITY.md](SECURITY.md).

## Documentation

| Document | What's in it |
|---|---|
| [docs/usage.md](docs/usage.md) | Worked examples, scheduling, headless servers, shortcuts |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Fixes for common errors (macOS permissions, sign-in, region, rate limits) |
| [docs/how-it-works.md](docs/how-it-works.md) | Architecture, API endpoints, resume database, design decisions |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Dev setup, running tests, making changes |
| [CHANGELOG.md](CHANGELOG.md) | Release history |

## Disclaimer

Amazon Photos has **no public API**: the Amazon Drive API was retired in 2023. This tool uses the private endpoints that the Amazon Photos website itself uses, which Amazon may change at any time without notice. It is not affiliated with or endorsed by Amazon.

Use it only to download your own photos, or with the account owner's permission. You are responsible for complying with Amazon's terms of use.

## License

[MIT](LICENSE)
