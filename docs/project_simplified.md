# YouTube Downloader — Simple Overview

A short, easy-to-read guide to what this project is and how it works. For full technical
detail, see [`Project.md`](Project.md).

---

## What is it?

**YouTube Downloader** is a Windows desktop app that lets you download YouTube **videos** and
**playlists** to your computer. You paste a link, pick a quality, and the app saves it as:

- an **MP4 video** (you choose the resolution, e.g. 720p, 1080p, 4K), or
- an **MP3 audio file** (320 kbps).

It has a simple window where you build a list (a "queue") of things to download, then download
them all with one click. It shows the download progress, speed, and time remaining, and
remembers your settings between uses.

---

## Main Features

- Download single videos **or** whole playlists.
- Choose the quality for each item (the app shows the real qualities the video actually has).
- Save as video (MP4) or audio (MP3).
- A **download queue** — add several links, each with its own quality, and download them in
  order.
- **Thumbnails** and labels so you can see what's in the queue.
- A **progress bar** with download speed and estimated time left.
- **Cancel** a download at any time.
- An **error list** that shows anything that failed.
- **Light and dark themes**, and it remembers your last download folder.
- A built-in **"Updates" button** that checks if the download engine (yt-dlp) needs updating.
- **FFmpeg support** — uses system FFmpeg when available, or local binaries placed in the
  `ffmpeg/` folder. The executables are not included in the GitHub repository.

---

## Technologies Used

- **Python** — the programming language.
- **CustomTkinter** — used to build the modern-looking window and buttons.
- **yt-dlp** — the engine that talks to YouTube and downloads the media.
- **FFmpeg** — combines video and audio and creates MP3 files. It can be installed on the
  system or supplied through the local `ffmpeg/` folder.
- **Pillow** — handles the thumbnail images.
- **PyInstaller** — packages everything into a single `.exe` file.

---

## How It Is Organized

The whole program is in **one file**, `downloader.py`, split into clear parts:

| Part | What it does |
|---|---|
| **Settings Manager** | Saves and loads your preferences (theme, last folder). |
| **FFmpeg Manager** | Finds FFmpeg on your computer or uses binaries supplied in the local `ffmpeg/` folder. |
| **Helper functions** | Clean up file names, check links, format time/speed, load thumbnails. |
| **Queue Item Card** | The visual card for each item in the queue (thumbnail, title, quality menu, remove button). |
| **Download Manager** | Holds the queue and does the actual downloading in the background. |
| **Downloader GUI** | Builds the window and connects all the buttons to actions. |

A simple idea ties it together: the **window stays responsive** because downloading happens in
the **background**, and the background work sends progress messages back to the window to
update the progress bar.

---

## How You Use It (Typical Workflow)

1. **Paste a link** into the box and click **Add to Queue**.
2. The app looks up the video/playlist and shows it as a card with a **quality menu**.
3. Repeat to add more items if you want.
4. Pick an **output folder** (or use the saved one).
5. Click **Start Download**.
6. Watch the **progress bar**, speed, and time remaining.
7. When it's done, files are saved with their quality in the name, like
   `My Video [1080p].mp4` or `My Song [MP3].mp3`. Playlists go into their own folder.

If something goes wrong, the **View Errors** button shows what failed.

---

## How Downloading Works (Behind the Scenes)

- For a **single video**, the app asks YouTube which resolutions really exist and lists them.
- For a **playlist**, it offers standard choices (Best, 1080p, 720p, 480p, MP3) and downloads
  each video at the closest quality to your choice.
- For **MP3**, it grabs the best audio and converts it with FFmpeg.
- Downloads run in the background so you can still use the window, and you can cancel anytime.

---

## Settings & Files

- Your settings are saved in a small file at `~/.youtube_downloader/config.json`
  (just your theme and last-used folder).
- Downloaded files go to the folder you choose.

---

## Current Status

The app is working and includes everything listed above: video and playlist downloads, quality
selection, MP3, the queue, progress with speed/ETA, error reporting, themes, saved settings,
FFmpeg detection, the update check, and packaging into a `.exe`.

**Things to keep in mind:**

- FFmpeg executables are not included in the GitHub repository. When running from source,
  install FFmpeg or supply `ffmpeg.exe` and `ffprobe.exe` in a local `ffmpeg/` folder.
- The download engine (yt-dlp) needs to stay up to date, or YouTube changes can limit the
  available qualities. The **Updates** button helps with this.
- The packaged `.exe` can't update its built-in engine by itself — it has to be rebuilt.
- After a download finishes, the queue is cleared (including items that failed).

---

## Possible Future Improvements

- check for updates (For the whole application)
- change frontend from python to Html/css/js 
- parallel downloads to acheive speed but without ignoring performence.
- Downloading subtitles.
- Choosing which specific videos to download from a playlist.
