#!/usr/bin/env python3
import argparse
import os
import shutil
import sys
from typing import Any, Dict, List, Optional

try:
    import yt_dlp
except Exception as exc:  # pragma: no cover
    print("Error: yt-dlp is not installed. Install dependencies with: pip install -r requirements.txt", file=sys.stderr)
    raise


def ensure_directory_exists(path: str) -> None:
    if not os.path.isdir(path):
        os.makedirs(path, exist_ok=True)


def check_ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def build_ydl_options(args: argparse.Namespace) -> Dict[str, Any]:
    download_path = os.path.abspath(args.path)
    ensure_directory_exists(download_path)

    outtmpl = os.path.join(download_path, args.output)

    postprocessors: List[Dict[str, Any]] = []
    if args.audio_only:
        postprocessor_opts: Dict[str, Any] = {
            "key": "FFmpegExtractAudio",
            "preferredcodec": args.audio_format,
            "preferredquality": args.audio_quality,
        }
        postprocessors.append(postprocessor_opts)

    ydl_opts: Dict[str, Any] = {
        "outtmpl": {"default": outtmpl},
        "noprogress": False,
        "quiet": False,
        "no_warnings": False,
        "ignoreerrors": True,
        "retries": args.retries,
        "concurrent_fragment_downloads": args.fragment_threads,
        "postprocessors": postprocessors,
    }

    # Format selection
    if args.audio_only:
        ydl_opts["format"] = args.audio_format_selector
    else:
        ydl_opts["format"] = args.format

    # Subtitles handling
    if args.subtitles:
        ydl_opts.update(
            {
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": args.sub_langs,
                "subtitlesformat": "best",
                "embedsubtitles": args.embed_subtitles,
            }
        )

    # Cookies for downloading age-restricted/private content
    if args.cookies:
        ydl_opts["cookiefile"] = args.cookies

    # Proxy
    if args.proxy:
        ydl_opts["proxy"] = args.proxy

    # Rate limit
    if args.rate_limit:
        ydl_opts["ratelimit"] = args.rate_limit

    # Playlist selection
    if args.playlist_items:
        ydl_opts["playlist_items"] = args.playlist_items

    # Progress hook
    def progress_hook(status: Dict[str, Any]) -> None:
        if status.get("status") == "downloading":
            filename = status.get("filename", "")
            speed = status.get("speed")
            eta = status.get("eta")
            percent = status.get("_percent_str", "").strip()
            msg = f"[Downloading] {percent} {os.path.basename(filename)}"
            if speed:
                msg += f" at {human_readable_rate(speed)}"
            if eta:
                msg += f", ETA {eta}s"
            print(msg, end="\r", flush=True)
        elif status.get("status") == "finished":
            filename = status.get("filename", "")
            print(f"\n[Finished] Downloaded: {os.path.basename(filename)}")

    ydl_opts["progress_hooks"] = [progress_hook]

    return ydl_opts


def human_readable_rate(rate_bytes_per_sec: float) -> str:
    units = ["B/s", "KB/s", "MB/s", "GB/s"]
    rate = float(rate_bytes_per_sec)
    unit_index = 0
    while rate >= 1024.0 and unit_index < len(units) - 1:
        rate /= 1024.0
        unit_index += 1
    return f"{rate:.1f} {units[unit_index]}"


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="YouTube video/audio downloader powered by yt-dlp",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument(
        "urls",
        nargs="*",
        help="One or more YouTube URLs (video or playlist)",
    )

    parser.add_argument(
        "--urls-file",
        dest="urls_file",
        help="Path to a text file containing URLs (one per line)",
    )

    parser.add_argument(
        "-o",
        "--output",
        default="%(title)s.%(ext)s",
        help="Output filename template (yt-dlp template)",
    )

    parser.add_argument(
        "-p",
        "--path",
        default="downloads",
        help="Directory to save downloads",
    )

    parser.add_argument(
        "-f",
        "--format",
        default="bv*+ba/b",
        help="Format selector for video downloads (yt-dlp format syntax)",
    )

    parser.add_argument(
        "--audio-only",
        action="store_true",
        help="Download audio only and convert to specified audio format",
    )

    parser.add_argument(
        "--audio-format",
        default="mp3",
        choices=["mp3", "m4a", "wav", "flac", "opus", "vorbis", "aac", "alac"],
        help="Audio format when using --audio-only",
    )

    parser.add_argument(
        "--audio-quality",
        default="0",
        help="FFmpeg audio quality (0=best). For CBR like 192k, pass '192'",
    )

    parser.add_argument(
        "--audio-format-selector",
        default="bestaudio/best",
        help="Format selector used when --audio-only is set",
    )

    parser.add_argument(
        "--subtitles",
        action="store_true",
        help="Download subtitles (includes auto captions)",
    )

    parser.add_argument(
        "--sub-langs",
        default="all",
        help="Comma-separated subtitle languages (e.g. en,tr or 'all')",
    )

    parser.add_argument(
        "--embed-subtitles",
        action="store_true",
        help="Embed subtitles into the media file when possible",
    )

    parser.add_argument(
        "--cookies",
        help="Path to cookies file (Netscape format) for age-restricted/private videos",
    )

    parser.add_argument(
        "--playlist-items",
        help="Playlist video selection (e.g. 1-5,7,10)",
    )

    parser.add_argument(
        "--proxy",
        help="Proxy URL (e.g. socks5://127.0.0.1:1080 or http://user:pass@host:port)",
    )

    parser.add_argument(
        "--rate-limit",
        help="Maximum download rate (e.g. 2M, 500K)",
    )

    parser.add_argument(
        "--fragment-threads",
        dest="fragment_threads",
        type=int,
        default=10,
        help="Number of concurrent fragment downloads",
    )

    parser.add_argument(
        "--retries",
        type=int,
        default=10,
        help="Number of retries for download errors",
    )

    parser.add_argument(
        "--no-check-ffmpeg",
        action="store_true",
        help="Do not warn if ffmpeg is missing",
    )

    args = parser.parse_args(argv)

    if not args.urls and not args.urls_file:
        parser.error("Provide at least one URL or --urls-file")

    return args


def load_urls(args: argparse.Namespace) -> List[str]:
    urls: List[str] = []
    if args.urls:
        urls.extend(args.urls)
    if args.urls_file:
        file_path = os.path.abspath(args.urls_file)
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"URLs file not found: {file_path}")
        with open(file_path, "r", encoding="utf-8") as handle:
            for line in handle:
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    urls.append(stripped)
    # Deduplicate while preserving order
    seen = set()
    unique_urls: List[str] = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            unique_urls.append(url)
    return unique_urls


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    if not args.no_check_ffmpeg and not check_ffmpeg_available():
        print("Warning: ffmpeg not found in PATH. Some operations (merging, audio conversion, subtitle embedding) may fail.", file=sys.stderr)

    ydl_opts = build_ydl_options(args)

    urls = load_urls(args)
    if not urls:
        print("No URLs to download.", file=sys.stderr)
        return 1

    exit_code = 0
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for url in urls:
            print(f"\n=== Processing: {url} ===")
            try:
                ydl.download([url])
            except yt_dlp.utils.DownloadError as err:
                print(f"Error downloading {url}: {err}", file=sys.stderr)
                exit_code = 2
            except Exception as exc:
                print(f"Unexpected error for {url}: {exc}", file=sys.stderr)
                exit_code = 2
    return exit_code


if __name__ == "__main__":
    sys.exit(main())