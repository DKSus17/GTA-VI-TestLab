# GTA VI Test Lab v1.2.1

This Windows x64 release adds fresh PS5 downloads and Garage Studio to the story-save workflow introduced in v1.0.0.

## Changes since v1.0.0

- **Download from PS5** fetches a fresh GTA VI backup, verifies the transfer manifest and lists the decrypted slots with save times and SHA-256 digests.
- The download path fixes a crash caused by a stale hardware lookup during setup with an existing pairing.
- **Garage Studio** uses the Save Garage 1.48.0 engine to manage stock vehicles in owned standard garages. Queue additions, removals and replacements, then preview and export to a separate file with a backup and validation report.
- **Prepare Copy** and **Send to PS5** retain the same-account workflow. Backup selection accounts for slot capacity, and manual saves above the autosave limit can use an appropriately sized manual slot while preserving the original native autosave.

## PS5 validation

- **Download from PS5** passed an end-to-end test on a physical PS5 with this Windows x64 build. The app downloaded the story backup, decrypted two slots and verified the transfer manifest.
- **Send to PS5** is pending physical validation with this public build.

## Installation

1. Download `GTA-VI-TestLab-v1.2.1-windows-x64.zip` and `SHA256SUMS.txt`.
2. Run `Get-FileHash .\GTA-VI-TestLab-v1.2.1-windows-x64.zip -Algorithm SHA256` in PowerShell and compare the result with the manifest.
3. Extract the full ZIP and run `GTA-VI-TestLab.exe`. Keep the `_internal` directory beside the unsigned executable.

Use Windows 11 x64 and the Microsoft Visual C++ x64 Redistributable. PS5 transfers require a PS5 on the same local network, a compatible pairing and access to GarlicSaves through Save Garage Desktop under the same Windows account. A transfer back to PS5 requires a complete compatible backup for the same console and save account.

## Known limitations

- The application supports PS5 story saves and same-account restoration.
- Garage Studio works with standard garages already owned in the save. The Standout Collection ships with an empty catalog.
- Console and game compatibility vary by firmware, game version, region, save format and network. Check the restored slot in GTA VI after sending.

See the [user guide](https://github.com/DKSus17/GTA-VI-TestLab/blob/v1.2.1/docs/USER-GUIDE.md) for setup, backup handling and troubleshooting. [Contributors](https://github.com/DKSus17/GTA-VI-TestLab/blob/v1.2.1/CONTRIBUTORS.md) · [Third-party notices](https://github.com/DKSus17/GTA-VI-TestLab/blob/v1.2.1/docs/THIRD-PARTY-NOTICES.md)
