# GTA VI Test Lab

A portable Windows application for working with Grand Theft Auto VI story-mode saves from PlayStation 5. Download a fresh backup, manage vehicles in Garage Studio, or prepare a verified same-account restoration. Test Lab uses the Save Garage 1.48.0 engine.

[Download for Windows x64](https://github.com/DKSus17/GTA-VI-TestLab/releases/tag/v1.2.1) · [Setup and user guide](docs/USER-GUIDE.md) · [Changelog](CHANGELOG.md)

## What you can do

| Feature | What it does |
| --- | --- |
| **Open Save** | Inspect a decrypted `SARCxxxx` manual save or `memory.dat` autosave, including vehicle models, plates and locations where available. |
| **Download from PS5** | Fetch a fresh story backup, verify the transfer manifest and open a decrypted slot. The picker lists slots by known save time and shows their SHA-256 digests. |
| **Garage Studio** | Browse owned vehicles and standard garage spots. Queue additions, removals and replacements, then preview and export the changes with an original backup and a validation report. |
| **Prepare Copy** | Check a decrypted save against a compatible local backup and produce a working copy with a SHA-256 digest. |
| **Send to PS5** | Prepare a same-account restoration, preserve the original player profile and settings, and verify the encrypted playable images before transfer. |

## Install

1. Download `GTA-VI-TestLab-v1.2.1-windows-x64.zip` and `SHA256SUMS.txt` from the [v1.2.1 release](https://github.com/DKSus17/GTA-VI-TestLab/releases/tag/v1.2.1).
2. In PowerShell, compare the archive's SHA-256 with the entry in the manifest.

   ```powershell
   Get-FileHash .\GTA-VI-TestLab-v1.2.1-windows-x64.zip -Algorithm SHA256
   Get-Content .\SHA256SUMS.txt
   ```

3. Extract the entire ZIP and run `GTA-VI-TestLab.exe`. Keep `_internal` beside it. The unsigned portable build includes Python.

Use Windows 11 x64 with the Microsoft Visual C++ x64 Redistributable. Garage Studio needs a supported decrypted story save. PS5 transfers require both devices on the same local network and a GarlicSaves sign-in through Save Garage Desktop under the same Windows account. [Microsoft runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170) · [Save Garage setup](https://savegarage.dev/guides/how-to-use)

## Screenshots

Captured from Test Lab using synthetic save data.

![Main window showing the vehicle table and PS5 transfer controls](docs/screenshots/main.jpg)

![Garage Studio showing vehicles and available spots](docs/screenshots/garage-my.jpg)

![Vehicle Catalog showing stock vehicles and garage spot controls](docs/screenshots/garage-catalog.jpg)

![Garage Studio Standout Collection tab](docs/screenshots/garage-standout.jpg)

![Garage Studio showing queued changes and the preview controls](docs/screenshots/garage-pending.jpg)

## Scope

Test Lab supports PS5 story saves and same-account restorations. Garage Studio edits standard garages the save already owns. The Standout Collection tab ships with an empty catalog in this release. Compatibility depends on the game version, console firmware, region, account, save format and network.

See the [user guide](docs/USER-GUIDE.md) for pairing, backup locations, restoration requirements, data handling and troubleshooting.

## Build from source

Use 64-bit Python 3.13 with Tk on Windows. Install the pinned build dependencies in a virtual environment. The build script packages the application with PyInstaller.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m unittest discover
.\build.ps1 -Package
```

The app is built under `dist\GTA-VI-TestLab`. Find the ZIP and SHA-256 manifest under `dist\release`. Add `-DesktopShortcut` to create a local shortcut.

## Contributors and license

- **DKSuspect** — Creator, project owner and lead maintainer. [GitHub](https://github.com/DKSus17)
- **OpenAI Codex** — AI-assisted development, debugging, testing and reverse engineering.
- **ChatGPT** — Software architecture and technical guidance.
- **Claude Code** — AI-assisted development.
- **NotHGM and Save Garage contributors** — Original save engine. [Save Garage 1.48.0](https://github.com/NotHGM/save-garage/releases/tag/v1.48.0)
- **earthonion and GarlicTransfer contributors** — PS5 Data Transfer implementation. [GarlicTransfer](https://github.com/earthonion/GarlicTransfer)

GTA VI Test Lab is an independent, modified version of Save Garage for story mode and is unaffiliated with Rockstar Games, Take-Two Interactive, Sony and the upstream maintainers. It is distributed under GNU GPL version 3. [Contributors](CONTRIBUTORS.md) · [License](LICENSE) · [Save Garage notice](upstream/NOTICE) · [Save Garage credits](upstream/CREDITS.md) · [Third-party notices](docs/THIRD-PARTY-NOTICES.md)
