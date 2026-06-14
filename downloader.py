"""
YouTube Downloader v1.0
Modern GUI application for downloading YouTube videos and playlists
"""

import customtkinter as ctk
from tkinter import filedialog, messagebox
from PIL import Image
import yt_dlp
import os
import sys
import subprocess
import threading
import queue
import time
import re
import json
from pathlib import Path
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import urllib.request
from io import BytesIO

_SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0


# Set appearance mode and color theme
ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue") 


# ==================== SETTINGS MANAGER ====================

class SettingsManager:
    """Manages application settings persistence"""
    
    def __init__(self):
        self.config_file = Path.home() / '.youtube_downloader' / 'config.json'
        self.config_file.parent.mkdir(exist_ok=True)
        self.settings = self.load_settings()
    
    def load_settings(self):
        """Load settings from config file"""
        default_settings = {
            'theme': 'dark',
            'last_output_folder': str(Path.home() / 'Downloads'),
        }
        
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    default_settings.update(loaded)
            except (json.JSONDecodeError, PermissionError):
                pass
        
        return default_settings
    
    def save_settings(self):
        """Save settings to config file"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, indent=2)
        except PermissionError:
            pass
    
    def get(self, key, default=None):
        """Get setting value"""
        return self.settings.get(key, default)
    
    def set(self, key, value):
        """Set setting value"""
        self.settings[key] = value
        self.save_settings()


# ==================== FFMPEG MANAGER ====================

class FFmpegManager:
    """Manages FFmpeg binary detection"""
    
    def __init__(self):
        self.ffmpeg_path = None
    
    def check_and_setup(self):
        """Check for FFmpeg"""
        if self._check_system_ffmpeg():
            return True
        return self._check_bundled_ffmpeg()
    
    def _check_system_ffmpeg(self):
        """Check if FFmpeg is available in system PATH"""
        try:
            # creationflags suppresses the console flash when running as a --windowed exe
            result = subprocess.run(['ffmpeg', '-version'],
                                  capture_output=True,
                                  timeout=5,
                                  creationflags=_SUBPROCESS_FLAGS)
            if result.returncode == 0:
                self.ffmpeg_path = 'ffmpeg'
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            pass
        return False
    
    def _check_bundled_ffmpeg(self):
        """Check for bundled FFmpeg"""
        try:
            base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
            
            ffmpeg_dir = os.path.join(base_path, 'ffmpeg')
            
            if os.path.exists(ffmpeg_dir):
                # Support both Windows and Unix-like extensions
                ext = '.exe' if os.name == 'nt' else ''
                ffmpeg_exe = os.path.join(ffmpeg_dir, f'ffmpeg{ext}')
                if os.path.exists(ffmpeg_exe):
                    self.ffmpeg_path = ffmpeg_exe
                    return True
            
            return False
            
        except Exception as e:
            print(f"Error checking FFmpeg: {e}")
            return False
    
    def get_path(self):
        """Get FFmpeg executable path"""
        return self.ffmpeg_path


# ==================== UTILITY FUNCTIONS ====================

def sanitize_filename(filename):
    """Remove invalid characters from filename"""
    filename = re.sub(r'[<>:"/\\|?*]', '', filename).strip('. ')
    if not filename:
        filename = "untitled"
    return filename[:200]


def validate_youtube_url(url):
    """Validate if URL is a YouTube URL"""
    youtube_patterns = [
        r'youtube\.com/watch',
        r'youtube\.com/playlist',
        r'youtu\.be/',
        r'youtube\.com/shorts'
    ]
    
    for pattern in youtube_patterns:
        if re.search(pattern, url):
            return True
    return False


def format_time(seconds):
    """Format seconds to MM:SS"""
    if seconds is None or seconds < 0:
        return "..."
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes}:{secs:02d}"


def format_speed(bytes_per_sec):
    """Format speed in MB/s"""
    if bytes_per_sec is None or bytes_per_sec <= 0:
        return "0.0 MB/s"
    mb_per_sec = bytes_per_sec / (1024 * 1024)
    return f"{mb_per_sec:.1f} MB/s"


_thumbnail_cache = OrderedDict()
def download_thumbnail(url, size=(120, 90)):
    """Download and resize thumbnail; returns a PIL.Image (safe to call from any thread)."""
    cached = _thumbnail_cache.get(url)
    if cached is not None:
        _thumbnail_cache.move_to_end(url)
        return cached
    try:
        req = urllib.request.Request(
            url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            img = Image.open(BytesIO(response.read())).convert("RGB")
        img = img.resize(size, Image.Resampling.LANCZOS)
    except Exception:
        img = Image.new('RGB', size, color='#333333')

    if len(_thumbnail_cache) >= 50:
        _thumbnail_cache.popitem(last=False)
    _thumbnail_cache[url] = img
    return img


# ==================== QUEUE ITEM CARD ====================

class QueueItemCard(ctk.CTkFrame):
    """Custom widget for queue items with thumbnail and quality selector"""
    
    def __init__(self, parent, item_data, remove_callback, **kwargs):
        super().__init__(parent, **kwargs)
        
        self.item_data = item_data 
        self.remove_callback = remove_callback
        
        # Configure grid
        self.grid_columnconfigure(1, weight=1)
        
        # Thumbnail
        self.thumbnail_label = ctk.CTkLabel(self, text="", width=120, height=90)
        self.thumbnail_label.grid(row=0, column=0, rowspan=3, padx=10, pady=10, sticky="w")
        
        # Load thumbnail in background
        threading.Thread(target=self._load_thumbnail, daemon=True).start()
        
        # Title and badge
        title_frame = ctk.CTkFrame(self, fg_color="transparent")
        title_frame.grid(row=0, column=1, sticky="ew", padx=10, pady=(10, 0))
        
        # Type badge
        badge_color = ("#3B8ED0", "#1F6AA5") if item_data['type'] == 'video' else ("#2D8C44", "#106A43")
        badge_text = "VIDEO" if item_data['type'] == 'video' else f"PLAYLIST ({item_data['video_count']})"
        
        self.badge = ctk.CTkLabel(
            title_frame, 
            text=badge_text,
            fg_color=badge_color,
            corner_radius=6,
            width=100,
            height=20,
            font=ctk.CTkFont(size=10, weight="bold")
        )
        self.badge.pack(side="left", padx=(0, 10))
        
        # Title
        title_text = item_data['title']
        if len(title_text) > 60:
            title_text = title_text[:60] + "..."
        
        self.title_label = ctk.CTkLabel(
            title_frame,
            text=title_text,
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w"
        )
        self.title_label.pack(side="left", fill="x", expand=True)
        
        # Quality selector
        quality_frame = ctk.CTkFrame(self, fg_color="transparent")
        quality_frame.grid(row=1, column=1, sticky="ew", padx=10, pady=5)
        
        ctk.CTkLabel(
            quality_frame,
            text="Quality:",
            font=ctk.CTkFont(size=11)
        ).pack(side="left", padx=(0, 10))
        
        # Format qualities into readable strings
        quality_options = []
        self.format_map = {}
        
        for fmt in item_data.get('formats', []):
            quality_options.append(fmt['label'])
            self.format_map[fmt['label']] = fmt['format_id']
        
        self.quality_var = ctk.StringVar(value=quality_options[0] if quality_options else "Best")
        
        self.quality_selector = ctk.CTkComboBox(
            quality_frame,
            values=quality_options,
            variable=self.quality_var,
            width=280,
            state="readonly"
        )
        self.quality_selector.pack(side="left")
        
        # Remove button
        self.remove_btn = ctk.CTkButton(
            self,
            text="✕",
            width=40,
            height=40,
            font=ctk.CTkFont(size=18, weight="bold"),
            fg_color="#d32f2f",
            hover_color="#b71c1c",
            command=self._on_remove
        )
        self.remove_btn.grid(row=0, column=2, rowspan=3, padx=10, pady=10)
    
    def _load_thumbnail(self):
        """Load thumbnail image in background; CTkImage must be created on the main thread."""
        thumbnail_url = self.item_data.get('thumbnail')
        if not thumbnail_url:
            return
        pil_img = download_thumbnail(thumbnail_url, size=(120, 90))

        def apply():
            try:
                if not self.winfo_exists():
                    return
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(120, 90))
                self.thumbnail_label.configure(image=ctk_img, text="")
                self.thumbnail_label.image = ctk_img
            except Exception:
                pass

        try:
            self.after(0, apply)
        except Exception:
            pass

    def _on_remove(self):
        """Handle remove button click"""
        try:
            self.thumbnail_label.configure(image="")
        except Exception:
            pass
        self.thumbnail_label.image = None
        self.remove_callback(self)
    
    def get_selected_format(self):
        """Get the selected format ID, falling back to a sensible default."""
        selected_label = self.quality_var.get()
        return self.format_map.get(selected_label) or "bestvideo+bestaudio/best"


# ==================== DOWNLOAD MANAGER ====================

class DownloadManager:
    """Manages download queue and execution"""
    
    def __init__(self, ffmpeg_path=None):
        self.queue = []
        self.error_log = []
        self.cancel_flag = False
        self.is_downloading = False
        self.progress_queue = queue.Queue()
        self.ffmpeg_path = ffmpeg_path
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    def add_to_queue(self, url):
        """Add URL to download queue and fetch metadata with formats"""
        try:
            # Fetch metadata with all formats.
            # noplaylist=True ensures a "watch?v=X&list=Y" link is treated as a single
            # video (its real formats), while a pure "/playlist?list=Y" link still
            # returns flat entries. (The old key 'no_playlist' was a typo and ignored.)
            ydl_opts = {
                'no_warnings': True,
                'extract_flat': 'in_playlist',
                'nocheckcertificate': True,
                'quiet': True,
                'noplaylist': True,
                'logger': None
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                
                if 'entries' in info:
                    # Playlist - get first video's formats as representative
                    videos = [v for v in info['entries'] if v is not None]                    
                    
                    # Standard playlist quality options
                    resolutions = ["1080", "720", "480"]
                    formats = [
                        {"label": "Best Available Quality (MP4)", "format_id": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"}
                    ] + [
                        {"label": f"{res}p (MP4)", "format_id": f"bestvideo[height<={res}]+bestaudio/best"} for res in resolutions
                    ] + [{"label": "High Quality (MP3)", "format_id": "mp3"}]

                    item = {
                        'url': url,
                        'type': 'playlist',
                        'title': info.get('title', 'Unknown Playlist'),
                        'video_count': len(videos),
                        'status': 'pending',
                        'videos': videos,
                        'formats': formats,
                        'thumbnail': info.get('thumbnails', [{}])[-1].get('url') if info.get('thumbnails') else None
                    }
                else:
                    # Single video — reuse the info we already fetched (no second request)
                    formats = self._get_formats(url, info=info)

                    item = {
                        'url': url,
                        'type': 'video',
                        'title': info.get('title', 'Unknown Video'),
                        'video_count': 1,
                        'status': 'pending',
                        'videos': [info],
                        'formats': formats,
                        'thumbnail': info.get('thumbnails', [{}])[-1].get('url') if info.get('thumbnails') else None
                    }
                
                self.queue.append(item)
                return item
                
        except Exception as e:
            raise Exception(f"Failed to fetch video info: {str(e)}")
    
    def _get_formats(self, url, info=None):
        """Build the quality dropdown from the video's *real* available resolutions.

        Reuses pre-extracted info when available to avoid a second network request.
        Every resolution that has a real video stream is listed regardless of container,
        so VP9/AV1-only resolutions (commonly 1440p/2160p) are not hidden. The selector
        prefers mp4/m4a, falls back to any codec, and the output is remuxed to mp4.
        """
        if not info or not info.get("formats"):
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'skip_download': True,
                'check_formats': False,  # Faster extraction
                'noplaylist': True,
                'logger': None
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

        heights = set()
        for f in info.get("formats", []):
            height = f.get("height")
            vcodec = f.get("vcodec")
            if height and vcodec and vcodec != "none":
                heights.add(height)

        formats = [
            {
                "label": f"{height}p (MP4)",
                "format_id": (
                    f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]/"
                    f"bestvideo[height<={height}]+bestaudio/"
                    f"best[height<={height}]"
                ),
            }
            for height in sorted(heights, reverse=True)
        ]

        # Fallback for videos that expose no per-height video stream
        if not formats:
            formats.append({"label": "Best Available (MP4)", "format_id": "bestvideo+bestaudio/best"})

        # Static MP3 option, always last
        formats.append({"label": "High Quality (MP3)", "format_id": "mp3"})

        return formats

    
    def remove_from_queue(self, index):
        """Remove item from queue by index"""
        if 0 <= index < len(self.queue):
            self.queue.pop(index)
    
    def clear_queue(self):
        """Clear entire queue"""
        self.queue.clear()
    
    def start_download(self, output_folder, quality_selections):
        """Start downloading queue in background thread"""
        self.cancel_flag = False
        self.is_downloading = True
        self.error_log.clear()
        
        thread = threading.Thread(
            target=self._download_worker,
            args=(output_folder, quality_selections),
            daemon=True
        )
        thread.start()
    
    def cancel_download(self):
        """Cancel ongoing download"""
        self.cancel_flag = True
    
    def _download_worker(self, output_folder, quality_selections):
        """Worker thread for downloading"""
        total_items = len(self.queue)
        
        for item_index, item in enumerate(self.queue):
            if self.cancel_flag:
                break
            
            item['status'] = 'downloading'
            
            self.progress_queue.put({
                'type': 'item_start',
                'current_item': item_index + 1,
                'total_items': total_items,
                'item_title': item['title']
            })
            
            # Get selected format for this item
            selected_format = quality_selections.get(item_index) or 'bestvideo+bestaudio/best'

            # Determine if audio or video based on format
            is_audio = (selected_format == "mp3")

            # Determine format suffix for folder/file naming
            if is_audio:
                suffix = " [MP3]"
                ext = "mp3"
            else:
                match = re.search(r"height<=([0-9]+)", selected_format)
                suffix = f" [{match.group(1)}p]" if match else " [Best]"
                ext = "mp4"

            # Determine output path for playlists
            if item['type'] == 'playlist':
                safe_folder = sanitize_filename(f"{item['title']}{suffix}")
                item_output = os.path.join(output_folder, safe_folder)
                os.makedirs(item_output, exist_ok=True)
            else:
                item_output = output_folder
            
            # Download videos
            total_videos = item['video_count']
            success_count = 0
            attempted = 0

            for video_index, video in enumerate(item['videos']):
                if self.cancel_flag:
                    break

                video_title = video.get('title', f'Video {video_index + 1}')
                video_id = video.get('id')
                if not video_id:
                    continue  # safety guard

                video_url = f"https://www.youtube.com/watch?v={video_id}"
                self.progress_queue.put({
                    'type': 'video_start',
                    'current_video': video_index + 1,
                    'total_videos': total_videos,
                    'video_title': video_title
                })

                attempted += 1
                if self._download_single_video(
                    video_url, item_output, selected_format, is_audio,
                    ext, video_title, video_index + 1, total_videos
                ):
                    success_count += 1

            if self.cancel_flag:
                item['status'] = 'cancelled'
            elif attempted == 0 or success_count == 0:
                item['status'] = 'failed'
            elif success_count < attempted:
                item['status'] = 'partial'
            else:
                item['status'] = 'completed'
        
        self.progress_queue.put({
            'type': 'complete',
            'cancelled': self.cancel_flag
        })
        
        self.is_downloading = False
    
    def _download_single_video(self, url, output_folder, format_id, is_audio, ext, video_title, current, total):
        """Download a single video with specific format"""
        safe_title = sanitize_filename(video_title)
        # Prepare download options
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'outtmpl': os.path.join(output_folder, f"{safe_title}.%(ext)s"),
            'ignoreerrors': True,
            'writethumbnail': not is_audio,
            'logger': None
        }

        # Add FFmpeg location
        if self.ffmpeg_path:
            ydl_opts['ffmpeg_location'] = self.ffmpeg_path

        # Set format
        if is_audio:
            # Fall back to 'best' so audio can still be extracted from a combined
            # stream when no audio-only format is offered (e.g. SABR-restricted videos).
            ydl_opts['format'] = 'bestaudio/best'
            ydl_opts['postprocessors'] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '320',
            }]
        else:
            ydl_opts['format'] = f"{format_id}/best"
            ydl_opts['merge_output_format'] = 'mp4'
            ydl_opts['postprocessors'] = [{
                'key': 'EmbedThumbnail',
            }]

        # Progress hook — throttle is per-video so the first frame of each video isn't dropped,
        # and we always emit a final frame on 'finished' so the progress bar reaches 100%.
        last_update = [0.0]

        def emit_progress(percentage, speed, eta):
            overall_percentage = min(100.0, ((current - 1) * 100 + percentage) / total)
            self.progress_queue.put({
                'type': 'progress',
                'percentage': overall_percentage,
                'speed': speed,
                'eta': eta,
                'current_video': current,
                'total_videos': total
            })

        def progress_hook(d):
            if self.cancel_flag:
                raise Exception("Download cancelled")

            status = d.get('status')
            if status == 'downloading':
                try:
                    now = time.time()
                    if now - last_update[0] < 0.1:
                        return
                    last_update[0] = now
                    downloaded = d.get('downloaded_bytes', 0)
                    total_bytes = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
                    percentage = (downloaded / total_bytes * 100) if total_bytes > 0 else 0
                    emit_progress(percentage, d.get('speed', 0), d.get('eta', 0))
                except Exception:
                    pass
            elif status == 'finished':
                try:
                    emit_progress(100.0, 0, 0)
                except Exception:
                    pass

        ydl_opts['progress_hooks'] = [progress_hook]

        # Download
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                result = ydl.extract_info(url, download=True)

                # ignoreerrors=True makes extract_info return None on per-video failure
                if result is None:
                    raise Exception("yt-dlp returned no result for this video")

                # Get actual resolution from the downloaded file metadata
                if is_audio:
                    suffix = " [MP3]"
                else:
                    fallback = result.get("height") or result.get("format_note") or result.get("resolution") or "Unknown"
                    suffix = f" [{fallback}p]" if isinstance(fallback, int) else f" [{fallback}]"

                new_name = f"{safe_title}{suffix}.{ext}"
                final_path = os.path.join(output_folder, new_name)
                src_path = os.path.join(output_folder, f"{safe_title}.{ext}")

                # If the final renamed file already exists and yt-dlp didn't produce a new
                # source file, this video was previously downloaded — report as skipped.
                if os.path.exists(final_path) and not os.path.exists(src_path):
                    self.progress_queue.put({
                        'type': 'video_skip',
                        'video_title': video_title
                    })
                    return True

                # Rename only the exact yt-dlp output; the old startswith() loop could
                # rename an unrelated file that happened to share the prefix.
                if os.path.exists(src_path):
                    try:
                        if os.path.exists(final_path):
                            os.remove(final_path)
                        os.rename(src_path, final_path)
                    except OSError:
                        pass
            return True
        except Exception as e:
            if not self.cancel_flag:
                self.error_log.append({
                    'video_title': video_title,
                    'error_reason': str(e),
                    'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
                })
                self.progress_queue.put({
                    'type': 'error',
                    'video_title': video_title,
                    'error': str(e)
                })
            return False


# ==================== MAIN GUI ====================

class DownloaderGUI:
    """Modern GUI application with CustomTkinter"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("YouTube Downloader v1.0 by Yahia Abdelillah Missouni")
        # Load icon
        if getattr(sys, 'frozen', False):
            # Running as exe
            icon_path = os.path.join(sys._MEIPASS, 'icon.ico')
        else:
            # Running as script
            icon_path = 'icon.ico'
        
        if os.path.exists(icon_path):
            self.root.iconbitmap(icon_path)
                
        # Calculate safe window height (usable screen height minus taskbar)
        screen_height = self.root.winfo_screenheight()
        # Use 850 or 80% of screen height, whichever is smaller, to avoid taskbar overlap
        safe_height = min(850, int(screen_height * 0.8))
        
        self.root.geometry(f"900x{safe_height}")
        self.root.minsize(850, 500)
        
        self._resize_timer = None
        self.root.bind("<Configure>", self._on_window_resize)
        
        # Initialize managers
        self.settings = SettingsManager()
        self.ffmpeg_manager = FFmpegManager()
        self.download_manager = DownloadManager()
        
        # Check FFmpeg
        if not self.ffmpeg_manager.check_and_setup():
            messagebox.showwarning(
                "FFmpeg Not Found",
                "FFmpeg is not installed. Audio conversion may not work.\n\n"
                "The program will continue, but MP3 downloads might fail."
            )
        else:
            self.download_manager.ffmpeg_path = self.ffmpeg_manager.get_path()
        
        # Variables
        self.queue_cards = []
        self.output_folder = ctk.StringVar(value=self.settings.get('last_output_folder'))
        self.theme_mode = self.settings.get('theme', 'dark')
        
        # Set theme
        ctk.set_appearance_mode(self.theme_mode)
        
        # Create GUI
        self.create_widgets()
        
        # Start progress checker
        self.check_progress()
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def create_widgets(self):
        """Create all GUI widgets"""
        
        # Main scrollable container to ensure all details are visible
        self.main_scroll = ctk.CTkScrollableFrame(self.root, fg_color="transparent")
        self.main_scroll.pack(fill="both", expand=True, padx=5, pady=5)
        
        main_container = ctk.CTkFrame(self.main_scroll, fg_color="transparent")
        main_container.pack(fill="both", expand=True, padx=15, pady=10)
        
        # ===== HEADER =====
        header_frame = ctk.CTkFrame(main_container, fg_color="transparent", height=60)
        header_frame.pack(fill="x", pady=(0, 10))
        
        # Title and description
        title_label = ctk.CTkLabel(
            header_frame,
            text="YouTube Downloader v1.0 by Yahia Abdelillah Missouni",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(anchor="w")
        
        desc_label = ctk.CTkLabel(
            header_frame,
            text="Download YouTube videos and playlists in your preferred quality - MP3 or MP4",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        desc_label.pack(anchor="w", pady=(5, 0))
        
        # Theme toggle button
        # Top-right action buttons (update check + theme toggle)
        header_buttons = ctk.CTkFrame(header_frame, fg_color="transparent")
        header_buttons.place(relx=1.0, rely=0.0, anchor="ne")

        self.update_btn = ctk.CTkButton(
            header_buttons,
            text="⟳ Updates",
            width=95,
            height=45,
            font=ctk.CTkFont(size=13),
            command=self.check_for_updates
        )
        self.update_btn.pack(side="left", padx=(0, 8))

        self.theme_btn = ctk.CTkButton(
            header_buttons,
            text="🌙" if self.theme_mode == "light" else "☀️",
            width=45,
            height=45,
            font=ctk.CTkFont(size=18),
            command=self.toggle_theme
        )
        self.theme_btn.pack(side="left")
        
        # ===== URL INPUT =====
        url_frame = ctk.CTkFrame(main_container)
        url_frame.pack(fill="x", pady=(0, 10))

        url_label = ctk.CTkLabel(
            url_frame,
            text="Add URL",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        url_label.pack(anchor="w", padx=15, pady=(15, 5))
        
        url_input_frame = ctk.CTkFrame(url_frame, fg_color="transparent")
        url_input_frame.pack(fill="x", padx=15, pady=(0, 10))
        
        self.url_entry = ctk.CTkEntry(
            url_input_frame,
            placeholder_text="Paste YouTube URL here...",
            height=35,
            font=ctk.CTkFont(size=13)
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        
        self.paste_btn = ctk.CTkButton(
            url_input_frame,
            text="📋 Paste",
            width=70,
            height=35,
            command=self._paste_from_clipboard
        )
        self.paste_btn.pack(side="left", padx=(0, 10))

        self.add_btn = ctk.CTkButton(
            url_input_frame,
            fg_color=("#3B8ED0", "#1F6AA5"),
            text="Add to Queue",
            width=120,
            height=35,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.add_to_queue
        )
        self.add_btn.pack(side="left")
        
        # ===== QUEUE =====
        queue_frame = ctk.CTkFrame(main_container)
        queue_frame.pack(fill="both", expand=True, pady=(0, 10))
        
        queue_header = ctk.CTkFrame(queue_frame, fg_color="transparent")
        queue_header.pack(fill="x", padx=15, pady=10)
        
        queue_label = ctk.CTkLabel(
            queue_header,
            text="Download Queue",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        queue_label.pack(side="left")
        
        self.clear_btn = ctk.CTkButton(
            queue_header,
            text="Clear All",
            width=100,
            height=28,
            fg_color=("#E44D4D", "#A32A2A"),
            hover_color="#b71c1c",
            command=self.clear_queue
        )
        self.clear_btn.pack(side="right")
        
        # Scrollable queue
        self.queue_scroll = ctk.CTkScrollableFrame(
            queue_frame,
            height=250,
            fg_color="transparent"
        )
        self.queue_scroll.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        
        # Empty state
        self.empty_label = ctk.CTkLabel(
            self.queue_scroll,
            text="No items in queue. Add a URL above to get started.",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.empty_label.pack(pady=40)
        
        # ===== OUTPUT FOLDER =====
        output_frame = ctk.CTkFrame(main_container)
        output_frame.pack(fill="x", pady=(0, 10))
        
        output_label = ctk.CTkLabel(
            output_frame,
            text="Output Folder",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        output_label.pack(anchor="w", padx=15, pady=(15, 5))
        
        output_input_frame = ctk.CTkFrame(output_frame, fg_color="transparent")
        output_input_frame.pack(fill="x", padx=15, pady=(0, 10))
        
        self.output_entry = ctk.CTkEntry(
            output_input_frame,
            textvariable=self.output_folder,
            height=35,
            state="readonly",
            font=ctk.CTkFont(size=12)
        )
        self.output_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        
        self.browse_btn = ctk.CTkButton(
            output_input_frame,
            text="Browse",
            width=100,
            height=35,
            command=self.browse_folder
        )
        self.browse_btn.pack(side="left")
        
        # ===== START BUTTON =====
        self.start_btn = ctk.CTkButton(
            main_container,
            text="▶ Start Download",
            height=45,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color=("#2D8C44", "#106A43"),
            hover_color="#388E3C",
            command=self.start_download
        )
        self.start_btn.pack(fill="x", pady=(0, 10))
        
        # ===== PROGRESS =====
        progress_frame = ctk.CTkFrame(main_container)
        progress_frame.pack(fill="x")
        
        progress_label = ctk.CTkLabel(
            progress_frame,
            text="Progress",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        progress_label.pack(anchor="w", padx=15, pady=(15, 5))
        
        # Progress bar
        self.progress_bar = ctk.CTkProgressBar(progress_frame, height=20)
        self.progress_bar.pack(fill="x", padx=15, pady=(0, 10))
        self.progress_bar.set(0)
        
        # Status labels
        self.status_label = ctk.CTkLabel(
            progress_frame,
            text="Ready to download",
            font=ctk.CTkFont(size=12),
            anchor="w"
        )
        self.status_label.pack(fill="x", padx=15, pady=2)
        
        self.current_label = ctk.CTkLabel(
            progress_frame,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="gray",
            anchor="w"
        )
        self.current_label.pack(fill="x", padx=15, pady=2)
        
        self.speed_label = ctk.CTkLabel(
            progress_frame,
            text="Waiting to start...",  # ← Show placeholder
            font=ctk.CTkFont(family="Consolas", size=11) if os.name == 'nt' else ctk.CTkFont(size=11),
            text_color="gray",
            anchor="w"
        )
        self.speed_label.pack(fill="x", padx=15, pady=(2, 15))
        
        # Control buttons
        control_frame = ctk.CTkFrame(progress_frame, fg_color="transparent")
        control_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        self.cancel_btn = ctk.CTkButton(
            control_frame,
            text="⏸ Cancel",
            width=120,
            height=35,
            fg_color=("#E44D4D", "#A32A2A"),
            hover_color="#8B0000",
            state="disabled",
            command=self.cancel_download
        )
        self.cancel_btn.pack(side="left", padx=(0, 10))
        
        self.errors_btn = ctk.CTkButton(
            control_frame,
            text="📋 View Errors (0)",
            width=140,
            height=35,
            command=self.show_errors
        )
        self.errors_btn.pack(side="left")
    
    def _paste_from_clipboard(self):
        """Replace URL entry contents with clipboard text, tolerating empty/non-text clipboard."""
        try:
            text = self.root.clipboard_get()
        except Exception:
            return
        self.url_entry.delete(0, 'end')
        self.url_entry.insert(0, text.strip())

    def add_to_queue(self):
        """Add URL to queue"""
        url = self.url_entry.get().strip()

        if not url:
            messagebox.showwarning("Empty URL", "Please enter a URL")
            return

        if not validate_youtube_url(url):
            messagebox.showerror("Invalid URL", "Please enter a valid YouTube URL")
            return

        if any(item.get('url') == url for item in self.download_manager.queue):
            messagebox.showinfo("Already in Queue", "This URL is already in the queue.")
            return

        # Show loading
        self.add_btn.configure(state="disabled", text="Loading...")
        self.root.update_idletasks()
        
        def fetch_and_add():
            try:                
                item = self.download_manager.add_to_queue(url)
                
                # Add to GUI (must be done in main thread)
                self.root.after(0, lambda: self._add_card_to_gui(item))
                self.root.after(0, lambda: self.url_entry.delete(0, 'end'))
                
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Error", str(e)))
            
            finally:
                self.root.after(0, lambda: self.add_btn.configure(state="normal", text="Add to Queue"))
        
        # Fetch in background
        self.download_manager.executor.submit(fetch_and_add)
    
    def _add_card_to_gui(self, item):
        """Add queue item card to GUI"""
        # Hide empty label
        self.empty_label.pack_forget()
        
        # Create card
        card = QueueItemCard(
            self.queue_scroll,
            item,
            remove_callback=self.remove_card
        )
        card.pack(fill="x", padx=5, pady=5)
        
        self.queue_cards.append(card)
    
    def remove_card(self, card):
        """Remove a queue card"""
        index = self.queue_cards.index(card)
        self.download_manager.remove_from_queue(index)
        self.queue_cards.remove(card)
        card.destroy()
        
        # Show empty label if queue is empty
        if not self.queue_cards:
            self.empty_label.pack(pady=40)
    
    @staticmethod
    def clear_thumbnail_cache():
        """Clear the global thumbnail cache to free memory"""
        _thumbnail_cache.clear()

    def clear_queue(self):
        """Clear all queue items"""
        if not self.queue_cards:
            return
        
        if messagebox.askyesno("Clear Queue", "Remove all items from queue?"):
            self.download_manager.clear_queue()
            
            for card in self.queue_cards:
                card.destroy()
            
            self.queue_cards.clear()
            self.clear_thumbnail_cache()
            self.empty_label.pack(pady=40)
    
    def browse_folder(self):
        """Browse for output folder"""
        folder = filedialog.askdirectory(initialdir=self.output_folder.get())
        if folder:
            self.output_folder.set(folder)
            self.settings.set('last_output_folder', folder)

    def _on_window_resize(self, event):
        """Force update idle tasks to smooth out the lag during resize"""
        if event.widget == self.root:
            if self._resize_timer is not None:
                self.root.after_cancel(self._resize_timer)
            # Small delay to prevent constant redraw during active dragging
            self._resize_timer = self.root.after(50, lambda: self.root.update_idletasks())
    
    def start_download(self):
        """Start download process"""
        if not self.queue_cards:
            messagebox.showwarning("Empty Queue", "Please add items to the queue first")
            return
        
        output = self.output_folder.get()
        if not os.path.exists(output):
            messagebox.showerror("Invalid Folder", "Output folder does not exist")
            return
        
        # Get quality selections from cards
        quality_selections = {i: card.get_selected_format() for i, card in enumerate(self.queue_cards)}

        # Disable controls
        self.set_controls_enabled(False)
        self.cancel_btn.configure(state="normal")
        
        # Reset progress and any state left over from a previous run
        self.progress_bar.set(0)
        self.status_label.configure(text="Starting download...")
        self.current_label.configure(text="")
        self.speed_label.configure(text="Waiting to start...")
        self.errors_btn.configure(text="📋 View Errors (0)")

        # Start download
        self.download_manager.start_download(output, quality_selections)
    
    def cancel_download(self):
        """Cancel download"""
        if messagebox.askyesno("Cancel", "Cancel current download?"):
            self.download_manager.cancel_download()
            self.status_label.configure(text="Cancelling...")
            self.cancel_btn.configure(state="disabled")
    
    def check_progress(self):
        """Check for progress updates"""
        try:
            # Process a limited number of messages per tick to keep GUI responsive
            for _ in range(10):
                if self.download_manager.progress_queue.empty():
                    break
                msg = self.download_manager.progress_queue.get_nowait()
                
                if msg['type'] == 'item_start':
                    self.status_label.configure(
                        text=f"Downloading {msg['current_item']}/{msg['total_items']}: {msg['item_title']}"
                    )
                
                elif msg['type'] == 'video_start':
                    self.current_label.configure(
                        text=f"Current: {msg['video_title']} ({msg['current_video']}/{msg['total_videos']})"
                    )
                
                elif msg['type'] == 'progress':
                    self.progress_bar.set(msg['percentage'] / 100)
                    speed_text = format_speed(msg['speed'])
                    eta_text = format_time(msg.get('eta'))
                    self.speed_label.configure(
                        text=f"Speed: {speed_text} | ETA: {eta_text} | Video {msg['current_video']}/{msg['total_videos']}"
                    )
                
                elif msg['type'] == 'video_skip':
                    self.current_label.configure(text=f"Skipped (exists): {msg['video_title']}")
                
                elif msg['type'] == 'error':
                    self.update_error_count()
                
                elif msg['type'] == 'complete':
                    self.on_complete(msg['cancelled'])
                    
            self.root.update_idletasks()
        except queue.Empty:
            pass
        
        self.root.after(33, self.check_progress)
    
    def on_complete(self, cancelled):
        """Handle download completion"""
        self.set_controls_enabled(True)
        self.cancel_btn.configure(state="disabled")
        
        if cancelled:
            self.status_label.configure(text="Download cancelled")
            messagebox.showinfo("Cancelled", "Download was cancelled")
        else:
            self.status_label.configure(text="Download complete!")
            self.progress_bar.set(1)
            
            error_count = len(self.download_manager.error_log)
            if error_count > 0:
                messagebox.showinfo(
                    "Complete",
                    f"Download complete with {error_count} error(s).\nClick 'View Errors' for details."
                )
            else:
                messagebox.showinfo("Complete", "All downloads completed successfully!")

        if not cancelled:
            # Clear queue only on successful completion
            self.download_manager.clear_queue()
            for card in self.queue_cards:
                card.destroy()
            self.queue_cards.clear()
            self.clear_thumbnail_cache()
            self.empty_label.pack(pady=40)
        
        # Reset display
        self.current_label.configure(text="")
        self.speed_label.configure(text="")
    
    def set_controls_enabled(self, enabled):
        """Enable/disable controls"""
        state = "normal" if enabled else "disabled"
        
        self.url_entry.configure(state=state)
        self.add_btn.configure(state=state)
        self.clear_btn.configure(state=state)
        self.browse_btn.configure(state=state)
        self.start_btn.configure(state=state)
        self.update_btn.configure(state=state)
        
        for card in self.queue_cards:
            card.quality_selector.configure(state="readonly" if enabled else "disabled")
            card.remove_btn.configure(state=state)
    
    def show_errors(self):
        """Show error log"""
        errors = self.download_manager.error_log
        
        if not errors:
            messagebox.showinfo("No Errors", "No errors to display")
            return
        
        # Create error window
        error_window = ctk.CTkToplevel(self.root)
        error_window.title(f"Error Log ({len(errors)} errors)")
        error_window.geometry("700x500")
        
        # Error text
        error_text = ctk.CTkTextbox(error_window, wrap="word", font=ctk.CTkFont(size=11))
        error_text.pack(fill="both", expand=True, padx=20, pady=20)
        
        for i, error in enumerate(errors, 1):
            error_text.insert("end", f"{i}. {error['video_title']}\n")
            error_text.insert("end", f"   Error: {error['error_reason']}\n")
            error_text.insert("end", f"   Time: {error['timestamp']}\n\n")
        
        error_text.configure(state="disabled")
        
        # Close button
        close_btn = ctk.CTkButton(
            error_window,
            text="Close",
            width=100,
            height=40,
            command=error_window.destroy
        )
        close_btn.pack(pady=(0, 20))
    
    def update_error_count(self):
        """Update error count"""
        count = len(self.download_manager.error_log)
        self.errors_btn.configure(text=f"📋 View Errors ({count})")
    
    def toggle_theme(self):
        """Toggle theme"""
        new_mode = "light" if self.theme_mode == "dark" else "dark"
        self.theme_mode = new_mode
        ctk.set_appearance_mode(new_mode)
        self.settings.set('theme', new_mode)
        
        # Update button icon
        self.theme_btn.configure(text="🌙" if new_mode == "light" else "☀️")

    # ===== yt-dlp update check =====

    @staticmethod
    def _version_key(version):
        """Turn a version string like '2026.06.09' into a comparable tuple of ints."""
        return tuple(int(n) for n in re.findall(r'\d+', version or ''))

    @staticmethod
    def _fetch_latest_ytdlp_version(timeout=6):
        """Fetch the latest yt-dlp version string from PyPI."""
        req = urllib.request.Request(
            "https://pypi.org/pypi/yt-dlp/json",
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.load(response)
        return data['info']['version']

    def check_for_updates(self):
        """Compare the installed yt-dlp against PyPI and offer to update (off the UI thread)."""
        if self.download_manager.is_downloading:
            messagebox.showinfo("Please Wait", "Cannot check for updates while a download is running.")
            return

        self.update_btn.configure(state="disabled", text="Checking...")

        def worker():
            try:
                current = yt_dlp.version.__version__
            except Exception:
                current = None
            try:
                latest = self._fetch_latest_ytdlp_version()
            except Exception as e:
                self.root.after(0, lambda err=str(e): self._on_update_check_error(err))
                return
            self.root.after(0, lambda: self._on_update_check_done(current, latest))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_check_error(self, err):
        """Handle a failed update check."""
        self.update_btn.configure(state="normal", text="⟳ Updates")
        messagebox.showerror("Update Check Failed", f"Could not check for updates:\n\n{err}")

    def _on_update_check_done(self, current, latest):
        """Present the result of a successful update check."""
        self.update_btn.configure(state="normal", text="⟳ Updates")

        if current and self._version_key(current) >= self._version_key(latest):
            messagebox.showinfo("Up to Date", f"yt-dlp is up to date (version {current}).")
            return

        # An update is available
        if getattr(sys, 'frozen', False):
            # The bundled engine can't be pip-updated in place inside a packaged build
            messagebox.showinfo(
                "Update Available",
                f"A newer yt-dlp is available.\n\nInstalled: {current}\nLatest: {latest}\n\n"
                "This packaged app bundles yt-dlp internally, so it can't update itself. "
                "Please download or rebuild a newer version of the app to get the update."
            )
            return

        if messagebox.askyesno(
            "Update Available",
            f"A newer yt-dlp is available.\n\nInstalled: {current}\nLatest: {latest}\n\nUpdate now?"
        ):
            self._run_ytdlp_update()

    def _run_ytdlp_update(self):
        """Run 'pip install -U yt-dlp[default]' in the background."""
        self.update_btn.configure(state="disabled", text="Updating...")
        self.status_label.configure(text="Updating yt-dlp, please wait...")

        def worker():
            try:
                result = subprocess.run(
                    [sys.executable, '-m', 'pip', 'install', '-U', 'yt-dlp[default]'],
                    capture_output=True, text=True, timeout=300,
                    creationflags=_SUBPROCESS_FLAGS
                )
                ok = result.returncode == 0
                output = (result.stdout or '') + (result.stderr or '')
            except Exception as e:
                ok, output = False, str(e)
            self.root.after(0, lambda: self._on_update_finished(ok, output))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_finished(self, ok, output):
        """Report the outcome of the pip update."""
        self.update_btn.configure(state="normal", text="⟳ Updates")
        self.status_label.configure(text="Ready to download")

        if ok:
            messagebox.showinfo(
                "Update Complete",
                "yt-dlp was updated successfully.\n\n"
                "Please restart the application for the update to take effect."
            )
        else:
            tail = "\n".join(output.strip().splitlines()[-5:]) if output.strip() else "Unknown error."
            messagebox.showerror("Update Failed", f"Could not update yt-dlp.\n\n{tail}")

    def on_closing(self):
        """Handle window close"""
        if self.download_manager.is_downloading:
            if messagebox.askyesno("Quit", "Download in progress. Quit anyway?"):
                self.download_manager.cancel_download()
                self.root.destroy()
        else:
            self.root.destroy()


# ==================== MAIN ====================

def main():
    root = ctk.CTk()
    app = DownloaderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()