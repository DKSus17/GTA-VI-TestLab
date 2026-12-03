# Bundled component notices

This document covers the Windows package. The application source, Save Garage notice and upstream acknowledgements accompany the release. The compiled package includes the Save Garage engine and the GarlicTransfer send-back code from that engine. Test Lab builds each catalog from the user's own compatible backup and uses GarlicSaves for key derivation. The upstream captured power-request fixture, fallback SQLite template, standalone PSK client and download worker are omitted. The source listener defaults to loopback for the key relay.

| Component | Source and terms |
| --- | --- |
| Save Garage 1.44.1 and vendored GarlicTransfer | GNU GPL v3 and applicable Save Garage additional terms. See [`LICENSE`](../upstream/LICENSE), [`NOTICE`](../upstream/NOTICE), and [`CREDITS.md`](../upstream/CREDITS.md). |
| CPython 3.13.17 and libffi | [Python Software Foundation and bundled terms](licenses/Python.txt) |
| Tcl and Tk 8.6.15 | [Tcl license](licenses/Tcl.txt) and [Tk license](licenses/Tk.txt) |
| OpenSSL 3.5.9 and 4.1.1 | [OpenSSL 3.5.9](licenses/OpenSSL-3.5.9.txt) and [OpenSSL 4.1.1](licenses/OpenSSL-4.1.1.txt) |
| SQLite 3.50.4 | [Public domain dedication](https://sqlite.org/copyright.html) |
| zlib 1.3.1 | [zlib license terms](licenses/zlib.txt) |
| cryptography 51.0.0 | [License selection](licenses/cryptography.txt), [Apache 2.0](licenses/cryptography-APACHE.txt), and [BSD](licenses/cryptography-BSD.txt) |
| cffi 2.1.1 | [MIT license](licenses/cffi.txt) |
| psutil 7.2.2 | [BSD license](licenses/psutil.txt) |
| PyInstaller 6.22.3 bootloader and runtime | [GPL with the PyInstaller distribution exception](licenses/PyInstaller.txt) |

Microsoft's Visual C++ runtime is a separate system dependency distributed by Microsoft. [Microsoft Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170)
