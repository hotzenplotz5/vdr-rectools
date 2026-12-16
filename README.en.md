# 🎬 vdr-rectools

**vdr-rectools** (formerly *vdr-reccleaner*) is a modular, fully automated Bash suite for the Video Disk Recorder (VDR). It is used for managing, repairing, converting, and seamlessly integrating VDR recordings into media centers like Plex or Kodi.

---

## ✨ Features

* **📥 Smart Import:** Automatically detects and processes various video formats (e.g., MKV, MP4, AVI, MOV) and codecs (H.264, HEVC, MiniDV, web formats), choosing the optimal import strategy (remuxing or re-encoding).
* **📝 Intelligent Metadata:** Reads `.nfo` files (title, plot) during import and writes them directly into the VDR's `info` file for a perfect presentation.
* **🎬 TVScraper Integration:** Optionally triggers a metadata scrape in VDR after import (modes: `immediate` or `batch`).
* **🛠️ Smart Repair:** Repairs faulty recordings in a two-stage process: first, a quick header fix, followed by a full re-encode if necessary.
* **💬 Auto-Subtitles:** Automatically searches for matching subtitles during import and saves them as an `.srt` file with the recording.
* **🔖 MKV Chapter Support:** Automatically extracts embedded chapters from MKV/MP4 files during import and converts them into VDR cut marks (`marks`), allowing seamless navigation via remote control.
* **�️ H.265 Shrink Mode:** Compresses large recordings into the space-saving HEVC (H.265) codec at the touch of a button.
* **🔊 Night-Mode (Audio-Normalize):** Downmixes 5.1/7.1 audio tracks (DTS/TrueHD) to TV-friendly stereo and normalizes the volume (Night-Mode) automatically during import/shrink.
* **✂️ Commercial Cut (In-Place):** Fully automated, lossless cutting (`-c copy`) based on VDR cut marks. The original file is overwritten directly to save disk space immediately.
* **📺 VDR OSD Integration:** Automatically integrates into the `reccmds.conf` command menu of the VDR (including Smart Downscaling).
* **✉️ Intelligent Reporting:** Sends success or failure reports via email.
* **📱 Push Notifications:** Optional delivery of status reports via Telegram directly to your smartphone.
* **🧹 Auto-Cleanup:** Finds and deletes empty recording folders in the video directory.
* **📊 Live Dashboard:** An interactive, colored console dashboard (`vdr-rectools status`) featuring progress bars, real-time logs, and disk space monitoring.
* **🌐 Web Dashboard (HTML):** Optional, auto-refreshing web interface for browsers (Desktop & Mobile) for live monitoring, including a built-in File Explorer.
* **⚡ Event-Driven Architecture:** Fully asynchronous job system (via `systemd.path`) for lag-free web UIs, real-time status feedback, and 0% CPU overhead while idle.
* **🖥️ PC Delegation (Handbrake):** Films requiring a re-encode can be marked for convenient external processing via a network share (Samba) without blocking the VDR import.

---

## 🏗️ Architecture & Job System
The web interface communicates with the backend via a modern, fully decoupled **Event-Driven Job System**:
* **Zero-Polling:** The web UI simply writes a job file. The Linux kernel (`systemd.path`) monitors the directory and triggers the worker (`vdr-rectools-worker`) exactly when needed as a `oneshot` service.
* **Live Status Feedback:** The worker writes active status updates (`.status`), which the web UI polls asynchronously. Users see real-time progress: *Queued -> Running -> Done*.
* **Crash-Safe:** Atomic file operations and strict Key-Value validation guarantee that no jobs are lost or corrupted data is processed.

---

## ⚙️ The Import Workflow in Detail

The import process is the core of `vdr-rectools`. The script scans the `IMPORT_DIR` for common video files like `.mkv`, `.mp4`, `.avi`, `.mov`, or `.ts`.
When a file is found, the following happens in the background:

1.  **Find Metadata:** The script looks for a corresponding `.nfo` file (e.g., `My Movie.nfo`). If `<title>` and `<plot>` are found, they are used for the VDR recording. Otherwise, the filename is used as the title.
2.  **Create Structure:** A VDR-compliant recording folder is created (e.g., `/srv/vdr/video/My_Movie/2026-04-22.10.00.1-0.rec/`).
3.  **Gentle Remuxing:** The source file (`.mkv`, `.mp4`, etc.) is converted into a VDR-compatible `.ts` file without quality loss (`-c copy`).
4.  **Repair & Index:** The new `.ts` file is processed by `smart_repair` to correct timestamps. Afterward, the VDR index (`index`) is regenerated.
5.  **Write Metadata:** The `info` file is populated with the title and description from step 1.
6.  **Subtitles & TVScraper:** The script searches for subtitles and (if configured) triggers the TVScraper plugin.
7.  **Cleanup:** After a successful import, the original file is deleted from the import directory.

---

## 📦 System Requirements

The script is optimized for Debian/Ubuntu-based systems (like yaVDR). The following dependencies are automatically resolved when installing the `.deb` package:

* `vdr`
* `ffmpeg`
* `bash` (>= 4.0)
* `coreutils`, `findutils`
* `subliminal` (for subtitle download)
* `bsd-mailx` or `mailutils` (for reporting)

---

## 🚀 Installation

### Option A: Installation via the pre-built `.deb` package (Recommended)
Download the latest release from the GitHub Releases page and install it conveniently via APT.

```bash
# Replace * with the current version number
sudo apt install ./vdr-rectools_*.deb
```

### Option B: Manual Installation from Source Code
This method is intended for developers or for manual customizations.

```bash
# Clone the repository
git clone https://github.com/hotzenplotz5/vdr-rectools.git
cd vdr-rectools

# Build & install the package
debuild -us -uc
# Replace * with the current version number
sudo dpkg -i ../vdr-rectools_*.deb
```

---

## ⚙️ Configuration

File: `/etc/vdr/vdr-rectools.conf`

| Variable | Description | Default |
| :--- | :--- | :--- |
| **AUTO_START_NIGHT** | Enables the nightly automatic scan (1=On, 0=Off) | `0` |
| **AUTO_TIMER** | General switch for timer-based actions | `0` |
| **IMPORT_DIR** | Path for video files to import | `/srv/video/Filme` |
| **VDR_HOOK_DIR** | Path to the VDR shutdown-hooks directory | `/etc/vdr/shutdown-hooks` |
| **MAIL_NOTIFY** | Email address for status reports | (empty) |
| **TELEGRAM_BOT_TOKEN** | API Token for your Telegram Bot | (empty) |
| **TELEGRAM_CHAT_ID** | Your personal Telegram Chat ID | (empty) |
| **AUTO_SUB_DOWNLOAD** | Automatic download of subtitles | `1` |
| **SUB_LANG** | Language for subtitles (e.g., de, en) | `de` |
| **AUDIO_NORMALIZE** | Audio downmix (stereo) & dialog normalization (1=On, 0=Off) | `0` |
| **AUTO_ENCODE_IMPORT** | Automatic re-encoding on import (1=On, 0=Off) | `1` |
| **ASK_BEFORE_ENCODE** | Ask via dashboard/mail before starting a re-encode (1=On, 0=Off) | `1` |
| **HTML_DASHBOARD** | Exports live status to an HTML page (1=On, 0=Off) | `0` |
| **HTML_PATH** | Path to save the Web Dashboard | `/var/www/html/rectools.html` |
| **LANGUAGE** | Language for the Web Dashboard (`de`, `en`, `es`, `fr`, `it`, `pl`, `pt`) | `de` |
| **CRF_H264_DEFAULT** | CRF value for H.264 (lower=better) | `23` |
| **PRESET_H264_DEFAULT** | Preset for H.264 (e.g., `medium`, `fast`) | `medium` |
| **CRF_H265_DEFAULT** | CRF value for H.265 (lower=better) | `23` |
| **PRESET_H265_DEFAULT** | Preset for H.265 (e.g., `medium`, `fast`) | `medium` |
| **HW_ACCEL** | Hardware acceleration (`none`, `nvenc`, `vaapi`, `qsv`) | `none` |
| **SHRINK_MAX_RES** | Maximum resolution (height) for shrink. `0`=disabled | `0` |
| **CRF_H264_FALLBACK** | CRF value for fallback encoding | `23` |
| **PRESET_H264_FALLBACK**| Preset for fallback encoding | `fast` |
| **MIN_COMPRESSION_RATIO_H264** | Max file size in % of original for H.264 encodes | `70` |
| **MIN_COMPRESSION_RATIO_H265** | Max file size in % of original for H.265 encodes | `50` |
| **MIN_COMPRESSION_RATIO_H264_FALLBACK** | Max file size in % of original for H.264 fallback | `70` |
| **MIN_FREE_GB** | Minimum free disk space in GB | `20` |
| **MAX_FILES** | Maximum number of files per run | `10` |
| **PAUSE_WORK** | Pause between work steps (seconds) | `30` |
| **PAUSE_CHECK** | Pause between file checks (seconds) | `2` |
| **SNAPSHOT_TIME** | Timestamp for generated preview images | `00:05:00` |
| **USE_TVSCRAPER** | Triggers tvscraper after import (1=On, 0=Off) | `0` |
| **TVSCRAPER_MODE** | TVScraper execution mode (`immediate`, `batch`) | `batch` |

---

## 🕹 Usage

### Terminal Commands
* `vdr-rectools start` - Starts a full scan (import & cleanup) in the background.
* `vdr-rectools import` - Starts only the import process.
* `vdr-rectools repair` - Starts a repair run for all recordings.
* `vdr-rectools status` - Shows PID, runtime, and the last log lines.
* `vdr-rectools osd-status` - Shows an OSD-optimized status (for VDR menus).
* `vdr-rectools diag` - Shows system diagnostic information (hardware accelerators, encoders).
* `vdr-rectools confirm` - Confirms or rejects a pending re-encode (incl. restore option).
* `vdr-rectools osd-confirm <yes|no>` - Confirms or rejects a pending re-encode via OSD.
* `vdr-rectools stop` - Stops running background processes cleanly.
* `vdr-rectools cron` - Simulates the timer call (checks `AUTO_START_NIGHT`).
* `vdr-rectools check_single <path>` - Checks a single recording for integrity.
* `vdr-rectools repair_single <path>` - Repairs a single recording (path to the .rec folder).
* `vdr-rectools cut_single <path>` - Cuts commercials for a single recording based on marks.
* `vdr-rectools shrink_single <path>` - Compresses a single recording to H.265.
* `vdr-rectools pes2ts_single <path>` - Converts a single PES recording to TS.

### Systemd Timer (Automation)
The timer is active by default and triggers the scan (usually at night). However, it only runs if `AUTO_START_NIGHT=1` is set.
```bash
sudo systemctl status vdr-rectools.timer
```

---

## 📈 Monitoring & Feedback

### Logging
All operations are logged in detail. This is the first place to check for problems:
* **Path:** `/var/log/vdr-rectools.log`
* **Content:** Start/stop times, FFmpeg output during remuxing, import results.

### Email Notifications
If `MAIL_NOTIFY` is set, the script sends an email after each run with:
* A summary of imported films and repaired recordings.
* Warnings if disk space is low (`MIN_FREE_GB`).
* Detailed error messages if an import or remuxing failed.

### Telegram Notifications
In addition to emails, the script can send push messages to a Telegram bot.
Just enter your `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in the configuration.
The script will instantly notify your smartphone upon successful imports or errors.

---

## 📺 VDR OSD Integration
The commands are automatically integrated into the VDR menu (Commands key within a recording):
* **Check integrity (Rectools):** Checks the current recording for stream errors.
* **Repair recording (Rectools):** Starts repair for the current recording.
* **Cut commercials (Rectools):** Cuts the recording based on VDR marks.
* **Save space H.265 (Rectools):** Converts the recording to HEVC.
* **Convert PES to TS (Rectools):** Converts an old PES recording to the TS format.

### Global OSD Menu (`commands.conf`)
You can add a dedicated menu to your main VDR `commands.conf` (e.g. `/var/lib/vdr/commands.conf` or `/etc/vdr/commands.conf`) to monitor the status and start global imports directly from your TV. The menu structure would look like this:

*   **VDR-Rectools** (Menu Title)
    *   **Show Status:** `/usr/bin/vdr-rectools osd-status`
    *   **Start Import (Background):** `/usr/bin/vdr-rectools import > /dev/null 2>&1 &`
    *   **Start PES to TS Conversion:** `/usr/bin/vdr-rectools pes2ts > /dev/null 2>&1 &`
    *   **---** (Separator)
    *   **Pending Re-Encode?** (Submenu)
        *   **YES, start Re-Encode now:** `/usr/bin/vdr-rectools osd-confirm yes`
        *   **NO, skip & ignore:** `/usr/bin/vdr-rectools osd-confirm no`
        *   **Process on PC (Handbrake):** `/usr/bin/vdr-rectools osd-confirm manual`

*(After modifying the `commands.conf`, you usually need to restart the VDR service).*

---

## 📄 License & Maintainer
GPL-3.0+ | Maintainer: **Holger Schvestka** <hotzenplotz5@gmx.de>


## Optional Plex/Kodi export

Plex aliases are no longer created inside VDR recording directories. Canonical 00001.srt subtitles remain independent of export.

PLEX_EXPORT=0 is the default in /etc/vdr/vdr-rectools.conf. To enable export, set PLEX_EXPORT=1 and PLEX_EXPORT_DIR="/srv/plex-export". Pre-create this directory with appropriate write permissions; it must be disjoint from VIDEO_DIR and not reachable through other VDR directory links. Point your media server at the export tree only. The export mirrors recording paths and links single-segment TS recordings; multi-segment recordings are skipped and matching previously generated export links are withdrawn on the next scan. Existing files are not overwritten. After moves, renames or deletions, old export links may remain and must be cleaned manually in the separate export tree.

Upgrades do not remove historical aliases. With no active recording, playback or rectools job, run vdr-rectools plex-cleanup for a read-only preview. Run vdr-rectools plex-cleanup --apply --backup /var/tmp/rectools-plex-backup.json to remove matching aliases. The backup must not exist and must be outside VIDEO_DIR. The JSON contains relative paths and link targets for manual restoration; original files are preserved. Ambiguous links and aliases referenced within the scanned tree are skipped. References outside the scanned tree and linked subtrees are not fully covered. Restart VDR when idle to refresh cached recording sizes.

Regression tests: python3 tests/test_plex_export.py.
