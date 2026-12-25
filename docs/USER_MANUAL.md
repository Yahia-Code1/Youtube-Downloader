# YouTube Downloader — User Manual

A simple, step-by-step guide to using the app.

---

## 1. Getting Started

You can run the app in one of two ways:

- **Packaged app:** double-click `YouTubeDownloader.exe`.
- **From source:** install the requirements and run the script:
  ```bash
  pip install -r requirements.txt
  python downloader.py
  ```

When the app opens, you'll see the main window with an address box at the top, an empty
download queue in the middle, an output-folder box, and a **Start Download** button.

> If FFmpeg cannot be found, you may see a warning. The app still opens, but MP3 conversion
> requires FFmpeg. When running from source, install FFmpeg and make it available through your
> system `PATH`, or create a local `ffmpeg/` folder beside `downloader.py` and place
> `ffmpeg.exe` and `ffprobe.exe` in it. A packaged build includes FFmpeg only if the binaries
> were supplied when that build was created.

---

## 2. The Main Window

| Area | What it does |
|---|---|
| **Add URL** box | Paste a YouTube link here. |
| **📋 Paste** button | Pastes whatever link you copied. |
| **Add to Queue** button | Looks up the link and adds it to the list. |
| **Download Queue** | Shows each item with a thumbnail, title, and quality menu. |
| **Output Folder** + **Browse** | Where your files will be saved. |
| **▶ Start Download** | Begins downloading everything in the queue. |
| **Progress** area | Progress bar, status, speed, and time remaining. |
| **⏸ Cancel** | Stops the current download. |
| **📋 View Errors** | Shows anything that failed. |
| **⟳ Updates** (top right) | Checks whether the download engine needs updating. |
| **☀️ / 🌙** (top right) | Switches between light and dark theme. |

---

## 3. Downloading a Single Video

1. Copy the video link from YouTube (e.g. `https://www.youtube.com/watch?v=...`).
2. Paste it into the **Add URL** box (or click **📋 Paste**).
3. Click **Add to Queue**. The app loads the video and shows it as a card.
4. Open the card's **Quality** menu and pick a resolution (for example `1080p (MP4)`)
   or choose **High Quality (MP3)** for audio only.
5. Make sure the **Output Folder** is where you want the file.
6. Click **▶ Start Download**.

When it finishes, the file appears in your output folder with the quality in its name, for
example `My Video [1080p].mp4` or `My Song [MP3].mp3`.

---

## 4. Downloading a Playlist

1. Copy the playlist link (e.g. `https://www.youtube.com/playlist?list=...`).
2. Paste it and click **Add to Queue**. The card shows a green **PLAYLIST (n)** badge with
   the number of videos.
3. Choose a quality: **Best Available**, **1080p**, **720p**, **480p**, or **MP3**.
   Each video is downloaded at the closest quality at or below your choice.
4. Click **▶ Start Download**.

All the playlist's videos are saved together in a new folder named after the playlist.

---

## 5. Building a Queue

You can add several links before starting:

- Add as many videos and playlists as you like — each gets its own quality menu.
- Remove a single item with the red **✕** button on its card.
- Remove everything with the **Clear All** button.

When you click **Start Download**, every item is downloaded in order.

---

## 6. Watching Progress

While downloading you'll see:

- The **progress bar** filling up for the whole queue.
- The **status line** showing which item is downloading.
- The **speed** and **ETA** (estimated time left).

To stop, click **⏸ Cancel** and confirm. Files already finished are kept.

---

## 7. If Something Fails

If any video can't be downloaded, the app keeps going and records the problem. Click
**📋 View Errors** to see the list of failed items and the reasons.

---

## 8. Keeping the App Working (Important)

YouTube changes often, and the download engine (**yt-dlp**) must stay current. If you ever
notice that a video **only offers 360p** when you know higher qualities exist, the engine is
out of date.

- Click the **⟳ Updates** button to check and update (when running from source).
- If you use the packaged `.exe`, it can't update its built-in engine — download or rebuild a
  newer version of the app.

---

## 9. Settings

- Your **theme** (light/dark) and **last output folder** are remembered automatically.
- They're stored in `~/.youtube_downloader/config.json`.

---

## 10. Quick Troubleshooting

| Problem | What to do |
|---|---|
| Only 360p is offered | Update yt-dlp with the **⟳ Updates** button (or rebuild the app). |
| "Invalid URL" message | Make sure it's a YouTube video, playlist, Shorts, or `youtu.be` link. |
| MP3 download fails | Make sure FFmpeg is available through `PATH`, or that `ffmpeg.exe` and `ffprobe.exe` are present in the local `ffmpeg/` folder. |
| "Output folder does not exist" | Pick a valid folder with **Browse**. |
| App seems busy | A download or lookup is running in the background; give it a moment. |
