# YouTube Downloader

> Version 1.0.0 · by Yahia Abdelillah Missouni

A modern desktop application for downloading YouTube videos and playlists in your
preferred quality (MP4) or as audio (MP3). Built with
[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) and
[yt-dlp](https://github.com/yt-dlp/yt-dlp).

![Icon](Icon.png)

New here? Start with the [User Manual](docs/USER_MANUAL.md).

## Features

- **Single videos and playlists** — paste a video or playlist URL and add it to a queue.
- **Real quality detection** — for a single video, the quality dropdown is populated
  from the resolutions actually available for that video (including VP9/AV1-only
  resolutions such as 1440p/2160p). Playlists offer a standard set (Best / 1080p /
  720p / 480p / MP3), and each video is downloaded at the closest available quality at
  or below the chosen one.
- **MP3 export** — extract audio to 320 kbps MP3.
- **Download queue** — queue multiple items, each with its own quality selection.
- **Live progress** — overall progress bar with speed and ETA.
- **Light / dark theme** toggle, remembered between sessions.
- **Built-in update check** — the **⟳ Updates** button compares the installed yt-dlp
  against the latest release and can update it for you (when running from source).
- **FFmpeg support** — uses system FFmpeg when available, or local binaries placed in the
  `ffmpeg/` folder. The FFmpeg executables are not included in this repository.

## Requirements

- Python 3.9+
- The packages in [`requirements.txt`](requirements.txt)
- FFmpeg — either available on your `PATH` or supplied locally in the `ffmpeg/` folder
  next to the script (`ffmpeg.exe` and `ffprobe.exe` on Windows).

> **Note:** FFmpeg binaries are not included in this repository. When running from a fresh
> clone, install FFmpeg and add it to your `PATH`, or create the `ffmpeg/` folder and place
> both executables there.

> **Keep yt-dlp up to date.** YouTube changes its player frequently and older yt-dlp
> versions break — the classic symptom is the quality dropdown only offering a low
> resolution such as 360p. Use the in-app **⟳ Updates** button, or update manually with:
>
> ```bash
> pip install -U "yt-dlp[default]"
> ```
>
> When running the packaged executable, the bundled yt-dlp can't update itself in place —
> rebuild the app (`python build_exe.py`) so the new yt-dlp is bundled. Installing the
> `[default]` extra (see `requirements.txt`) also pulls `yt-dlp-ejs`, the signature
> solver used for full-format extraction.

## Running from source

```bash
pip install -r requirements.txt
python downloader.py
```

## Building a standalone executable

```bash
pip install -r requirements.txt
python build_exe.py
```

The executable is written to `dist/YouTubeDownloader.exe`. The build is configured to
include the `ffmpeg/` folder and the application icon.

> **Note:** To include FFmpeg in the standalone executable, create the local `ffmpeg/`
> folder and place `ffmpeg.exe` and `ffprobe.exe` in it before building. These binaries are
> excluded from the GitHub repository and must be supplied separately.

## Configuration

Settings (theme and last-used output folder) are stored in
`~/.youtube_downloader/config.json`.

## Documentation

- [User Manual](docs/USER_MANUAL.md) — step-by-step guide to using the app.
- [Project Overview](docs/project_simplified.md) — high-level, plain-language summary.
- [Project Documentation](docs/Project.md) — detailed technical reference.

## Roadmap

Planned improvements (not yet implemented):

- Application-wide update check (the current one updates the yt-dlp engine).
- Web-based frontend (HTML/CSS/JS).
- Parallel downloads, without sacrificing performance.
- Subtitle downloads.
- Selecting specific videos within a playlist.

## License

Source-available under the **PolyForm Noncommercial License 1.0.0** — see [`LICENSE`](LICENSE).

You may use, modify, and share this software for **noncommercial purposes** (personal use,
hobby projects, education, research). You may **not** sell it or use it for commercial gain.
