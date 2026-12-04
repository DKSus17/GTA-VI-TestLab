# GTA VI Test Lab user guide

## Installation and setup

Download the Windows x64 ZIP and `SHA256SUMS.txt` from the release. Compare the ZIP's hash against the manifest using `Get-FileHash -Algorithm SHA256` in PowerShell. Extract the entire ZIP and run `GTA-VI-TestLab.exe` with its `_internal` folder beside it. Use the x64 Visual C++ Redistributable on Windows 11. [Installation commands](../README.md#install) · [Microsoft runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170)

For PS5 transfers, connect the PC and PS5 to the same local network and keep internet access available for GarlicSaves. Sign in to your own GarlicSaves account through Save Garage Desktop under the Windows account that runs Test Lab. If several consoles respond to discovery, choose the intended one in Save Garage before trying again. A firmware change can require pairing again. [Save Garage setup](https://savegarage.dev/guides/how-to-use)

## Download a backup

1. Make a manual save in GTA VI and verify that the game has an autosave. Close any active transfer in Save Garage or GarlicTransfer.
2. Select **Download from PS5**. Test Lab reuses a compatible pairing if available. Follow the pairing and Data Transfer prompts if the console asks. If the app requests a power-button confirmation, briefly press the console's power button until it beeps and release it.
3. Choose the GTA VI account if prompted. Wait for the transfer, decryption and manifest verification to finish. Data Transfer can restart the PS5.
4. Choose a slot, then select **Open in Garage Studio** or **Open Save Folder**. The highest slot in the list has the latest known save time when that information is available.

Each download keeps the original encrypted files in `orig`, the decrypted story slots in `dec`, and the slot metadata in `download.json` within its session under `%LOCALAPPDATA%\SaveGarageTestLab\consoles`.

## Edit a copy in Garage Studio

1. Select **Open Save** and choose a decrypted `SARCxxxx` manual save or `memory.dat` autosave. Use **Choose Folder** and **Refresh** to browse a local collection.
2. Open **Garage Studio**. Review owned vehicles and available spots in **My Garage**. Select the vehicles to remove and choose **Remove selected**.
3. Use **Vehicle Catalog** to choose stock vehicles. Select **Add to the chosen spot** for a specific spot or **Add selected to free spots** to fill available standard spots. To replace a parked car, select it in **My Garage**, choose a vehicle in the catalog and select **Replace selected car**.
4. Open **Pending Changes** to review the plan. Use **Preview changes** to run the edit and inspect the result. Use **Undo last** or **Clear all** to revise it.
5. Select **Apply & Export** to back up the source and write an edited copy. The output includes a validation report and a SHA-256 digest. Backups and exports are stored under `%LOCALAPPDATA%\SaveGarageTestLab\garage`.

The selected source file stays intact. The **Standout Collection** tab has an empty catalog in this release. Garage Studio works on standard garages already owned in the save.

## Prepare a copy or restore to PS5

**Prepare Copy** checks a decrypted save against a compatible local backup. Find the copy and `validation.json` in the output directory shown in the log under `%LOCALAPPDATA%\SaveGarageTestLab\prepared`.

**Send to PS5** uses a compatible template from the selected console and same save account. Keep a recoverable original with the player profile, settings and native autosave. Sending a manual save also requires a sufficiently large native manual slot. Close concurrent transfer tools before starting.

1. Select **Send to PS5** with the intended story save open. Test Lab prepares and verifies the encrypted images.
2. Follow the destination preparation steps from Save Garage only after confirming that the original can be restored. On the console, open **Settings → System → System Software → Data Transfer** and choose **Save Garage** when Test Lab is waiting. [Save Garage restoration guide](https://savegarage.dev/guides/how-to-use)
3. After the transfer finishes, launch GTA VI and verify the save in **Continue** or **Load Game**. Use **Load Game** and choose the reported manual slot for a save that exceeds the autosave slot's capacity.

A fitting manual save is placed in a compatible manual slot and the native autosave. A larger manual save is placed in the compatible manual slot and the package carries the original native autosave. An autosave selection supplies the autosave as its playable slot. The package retains player profile and settings. Other playable slots remain in the original backup.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The app does not open | Extract the whole ZIP, verify its hash, keep `_internal` beside the executable and check the x64 runtime. |
| The PS5 does not appear or stops before the first file | Confirm both devices are on the same LAN. Check pairing for the current firmware, close concurrent transfer tools and check firewall, VPN and IPv6 settings. |
| GarlicSaves reports a sign-in or service problem | Renew your sign-in through Save Garage under the same Windows account. Check internet access and retry after any rate limit ends. |
| No compatible backup or slot is available | Use a complete original backup from the selected PS5 with the same account and title, including a native slot large enough for the save. |
| GTA VI starts a new game or the edited slot is missing | Check the selected PS5 account and slot. Use the known-good original if restoration is needed. |

[Save Garage transfer network guide](https://github.com/NotHGM/save-garage/blob/v1.44.1/docs/transfer-network.md)

## Data handling and limitations

Local inspection and Garage Studio run offline. Transfers use GarlicSaves for decryption, encryption, verification and key requests. Applicable save or account metadata is sent to that service. The console transfer itself travels over the local network.

Keep save files, backups, logs, pairing files and reports private. Reports and screenshots can contain account, console, network or save details. Test Lab works with PS5 story saves and same-account transfers. Compatibility varies by game version, firmware, region, save format and network. An offline validation verifies the generated files. Loading in GTA VI verifies the restoration in game.
