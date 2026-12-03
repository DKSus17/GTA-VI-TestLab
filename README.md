# GTA VI Test Lab

GTA VI Test Lab is a standalone Windows application for testing Grand Theft Auto VI story-mode saves on PlayStation 5. Open a decrypted save, inspect its owned vehicles, prepare a verified copy, or build an encrypted restoration for your own console using Save Garage and GarlicSaves.

Created and maintained by **DKSuspect**. The desktop interface, integration, and documentation were developed with AI assistance. [GitHub profile](https://github.com/DKSus17)

GTA VI Test Lab is an independent, modified version of Save Garage. It is intended exclusively for story mode and is unaffiliated with Rockstar Games, Take-Two Interactive, Sony, and NotHGM.

[Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)](https://github.com/NotHGM/save-garage)

## Features

- Open a decrypted `SARCxxxx` manual save or `memory.dat` autosave. Choose a folder to list supported saves and refresh it as files change.
- Inspect owned vehicles, plates, preset IDs and locations when those fields are available in the save.
- Use **Prepare Copy** to validate a decrypted working copy against a compatible local backup. The output includes a JSON validation report and a SHA-256 digest of the prepared story payload.
- Use **Send to PS5** to prepare a same-account restoration. Test Lab retains the original player profile and settings, then encrypts and reopens the playable images to verify their contents before offering the package to the console.
- Watch file confirmations and review the transfer log. Original Save Garage backups are read as templates and remain available for recovery.

## Screenshot

The vehicle table shows a synthetic example save.

![GTA VI Test Lab main window on Windows 11](docs/screenshots/main.jpg)

## Requirements

- Windows 11 on x64. Install the Microsoft Visual C++ x64 Redistributable if it is missing. [Microsoft runtime download](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170)
- A decrypted GTA VI story save named `SARC` followed by four digits or `memory.dat`.
- For **Prepare Copy** or **Send to PS5**, an original compatible GTA VI download in the local history of Save Garage Desktop. The integration uses the Save Garage 1.44.1 layout. [Save Garage v1.44.1](https://github.com/NotHGM/save-garage/releases/tag/v1.44.1)
- For **Send to PS5**, a PS5 and Windows PC on the same local network, a pairing for the console's current firmware, and internet access to GarlicSaves. Sign in with your own GarlicSaves account in Save Garage on the same Windows account. [Save Garage setup guide](https://savegarage.dev/guides/how-to-use)
- The transfer backup must contain the player profile, settings, and native autosave. Sending a manual save also requires a compatible native manual slot.

## Installation

1. Download `GTA-VI-TestLab-v1.0.0-windows-x64.zip` and `SHA256SUMS.txt` from the v1.0.0 release. [GitHub Releases](https://github.com/DKSus17/GTA-VI-TestLab/releases)
2. Verify the archive in PowerShell. Its `Hash` must match the entry in `SHA256SUMS.txt`, ignoring letter case.

   ```powershell
   Get-FileHash -Algorithm SHA256 .\GTA-VI-TestLab-v1.0.0-windows-x64.zip
   Get-Content .\SHA256SUMS.txt
   ```

3. Extract the archive and run `GTA-VI-TestLab.exe`. Keep the `_internal` folder beside the executable. The portable download uses an unsigned executable and includes its Python runtime.

## Usage

1. Make a manual save in GTA VI and verify that the game has created an autosave. In Save Garage Desktop, sign in to GarlicSaves, pair with your PS5, and download an original backup for your user. Keep a recoverable original before making any change to the console. [Save Garage backup walkthrough](https://savegarage.dev/guides/how-to-use)
2. In Test Lab, choose **Open Save** and select the decrypted experimental `SARCxxxx` or `memory.dat` file. Use **Choose Folder** and **Refresh** to browse a local collection. Inspect the vehicle table before preparing or sending the save.
3. For an offline verification, select **Prepare Copy**. Find the copy and `validation.json` in the output folder reported in the log under `%LOCALAPPDATA%\SaveGarageTestLab\prepared`.
4. To transfer, close any active transfer in Save Garage or GarlicTransfer and select **Send to PS5**. Test Lab finds a compatible backup and checks the encrypted images. A selected manual save is written into a compatible manual slot and the native autosave. An autosave selection supplies the autosave as the only playable slot. Both packages retain the original player profile and settings. The normal PS5 transfer workflow requires a destination free of GTA VI saved data. Follow the upstream removal steps only after you have verified that the original can be restored. [Save Garage send-back instructions](https://savegarage.dev/guides/how-to-use)
5. When Test Lab is waiting, open **Settings → System → System Software → Data Transfer** on your PS5 and choose **Save Garage**. The console name comes from the reused transfer component. Wait for the console to finish.
6. Open GTA VI and verify the save in **Continue** or **Load Game**, as applicable. A completed transfer confirms the files the PS5 received. Loading the save in GTA VI is the acceptance check.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The application does not start | Extract the whole ZIP, confirm the SHA-256, keep `_internal` beside the executable, and check the x64 Visual C++ runtime. |
| No compatible local backup | Download a fresh, complete original in Save Garage Desktop under the same Windows user. Select the intended PS5 in Save Garage if multiple consoles are saved. Use the same game title and PS5 save account. |
| GarlicSaves sign-in, service or rate-limit error | Renew your sign-in in Save Garage, check internet access and retry after any rate limit ends. Test Lab uses the existing local session when you start a send. |
| PS5 is missing or stalls before the first file | Confirm both devices are on the same private LAN, check pairing for the current firmware, close concurrent transfer tools, and consult the upstream Windows networking guide for firewall, VPN and IPv6 checks. |
| GTA VI starts a new game or the experimental save is absent | Treat the restore as unsuccessful. Confirm the backup includes the native autosave, profile and settings, and that the intended PS5 user started the game. Use Save Garage to restore the known-good original if needed. |
| The slot is too small | Use a smaller compatible decrypted save. Sending a manual save also uses the native autosave and must meet its size limit. |

[Save Garage transfer network guide](https://github.com/NotHGM/save-garage/blob/v1.44.1/docs/transfer-network.md)

## FAQ

**Does Test Lab edit vehicles or create saves?** It reads the inventory from an existing, decrypted story-mode save and prepares it for testing. Create edits in a compatible tool before opening them here.

**Can I use it offline?** Opening a decrypted save and preparing a copy run locally. Preparing needs a compatible backup. Sending requires GarlicSaves and the PS5 on your local network.

**Do I enter my PlayStation Network password?** Use your own GarlicSaves sign-in through Save Garage. Test Lab has no PlayStation Network sign-in screen.

**Can I move a save to a different PS5 user?** This workflow restores to the account associated with the selected local backup and paired console.

**Where are my files?** Backups are read from Save Garage's local history. Test Lab keeps working data, prepared copies and logs under `%LOCALAPPDATA%\SaveGarageTestLab`. Keep these folders private. Logs, reports and screenshots can contain save or network details.

## Known limitations and privacy

- The application targets PS5 story saves. Xbox, PC builds, GTA Online, cross-account transfers and arbitrary encrypted save imports are outside its scope.
- Compatibility varies with save format, game version, console firmware, region, account, and network. A save that opens in the vehicle viewer can still fail encryption, transfer, or in-game loading.
- A restoration contains only the selected playable slot or slots, the player profile, and settings. Older playable slots from the original backup stay in the original backup.
- Test Lab sends save material and account metadata to GarlicSaves for encryption and re-verification. It also uses GarlicSaves for transfer key requests. The prepared package travels to the PS5 over the local network.
- Test Lab uses the signed-in Save Garage session locally and stores a local pairing for transfer. Set up your own sign-in and pairing on each computer. Keep session, pairing, backup, and prepared-save files out of public reports.

## Build from source

Use 64-bit Python 3.13 with Tk on Windows. The packaged build uses PyInstaller and keeps its working files under `build` and `dist`.

Use the Test Lab build requirements for this application. They pin a newer `cryptography` wheel than the original Save Garage snapshot.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build.ps1 -Package
```

The portable executable is in `dist\GTA-VI-TestLab`, and the ZIP and SHA-256 manifest are in `dist\release`. Add `-DesktopShortcut` to create the local desktop shortcut.

## Credits and license

- **DKSuspect** created and maintains GTA VI Test Lab. [GitHub](https://github.com/DKSus17)
- **NotHGM and Save Garage contributors** provide the save engine and integration. The vendored source is a subset of Save Garage 1.44.1 at `86a3856ab3bdd790a2f59502a2cc3caec14a8ec6`. The bundled transfer code retains the send-back path and omits the upstream standalone download fixtures and static PSK tooling. [Upstream source and release](https://github.com/NotHGM/save-garage/releases/tag/v1.44.1)
- **earthonion and GarlicTransfer contributors** provide the PS5 Data Transfer implementation used by Save Garage. [GarlicTransfer](https://github.com/earthonion/GarlicTransfer)
- **GarlicSaves** provides the online save encryption, decryption and transfer key service. [GarlicSaves](https://garlicsaves.com)

GTA VI Test Lab is distributed under GNU GPL version 3. Save Garage's additional terms and original third-party attributions accompany its code. [License](LICENSE) · [Upstream notice](upstream/NOTICE) · [Upstream credits](upstream/CREDITS.md) · [Bundled component notices](docs/THIRD-PARTY-NOTICES.md) · [Changelog](CHANGELOG.md)
