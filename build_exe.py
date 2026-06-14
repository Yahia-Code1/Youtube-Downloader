"""
Build script for creating standalone executable
Run: python build_exe.py
"""

import PyInstaller.__main__
import os

script_dir = os.path.dirname(os.path.abspath(__file__))
ffmpeg_folder = os.path.join(script_dir, 'ffmpeg')

args = [
    'downloader.py',
    '--name=YouTubeDownloader',
    '--onefile',
    '--windowed',
    '--icon=icon.ico',
    f'--add-data={ffmpeg_folder};ffmpeg',
    '--add-data=icon.ico;.',
    # Bundle the yt-dlp-ejs signature-solver scripts; PyInstaller has no hook for it,
    # so its package data must be collected explicitly for full-format extraction.
    '--collect-all=yt_dlp_ejs',
    '--clean',
]

PyInstaller.__main__.run(args)

print("\n" + "="*60)
print("Build complete!")
print("Executable: dist/YouTubeDownloader.exe")
print("="*60)