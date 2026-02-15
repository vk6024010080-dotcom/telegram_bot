# bot.py
import os
import logging
import yt_dlp
import subprocess  # <-- for ffmpeg
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv  # <-- import dotenv

# ---------------- Load environment ----------------
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("Error: BOT_TOKEN not found. Please set it in your .env file.")

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

MAX_FILE_SIZE_MB = 50  # Telegram bot limit
COMPRESS_RESOLUTION = 480  # target height in pixels for large video compression

# ---------------- Helper Functions ----------------

def is_youtube_url(url: str) -> bool:
    return "youtube.com" in url or "youtu.be" in url

def is_tiktok_url(url: str) -> bool:
    return "tiktok.com" in url

def download_video(url: str) -> str | None:
    ydl_opts = {
        "outtmpl": f"{DOWNLOAD_DIR}/%(title)s.%(ext)s",
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        # "ffmpeg_location": "ffmpeg",  # assume ffmpeg is in PATH
        "noplaylist": True,
        "quiet": True,
         "js_runtime": "node",
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        if not filename.endswith(".mp4"):
            filename = filename.rsplit(".", 1)[0] + ".mp4"
        return filename

def compress_video(filepath: str) -> str:
    """
    Compress a video to stay under MAX_FILE_SIZE_MB using ffmpeg.
    Returns the new compressed filepath.
    """
    base, ext = os.path.splitext(filepath)
    compressed_path = f"{base}_compressed.mp4"
    try:
        subprocess.run([
            "ffmpeg",
            "-i", filepath,
            "-vf", f"scale=-2:{COMPRESS_RESOLUTION}",  # maintain aspect ratio
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "28",  # adjust CRF for quality/size
            "-c:a", "aac",
            "-b:a", "128k",
            "-y",  # overwrite output
            compressed_path
        ], check=True)
        return compressed_path
    except subprocess.CalledProcessError as e:
        logging.error(f"FFmpeg compression failed: {e}")
        return filepath  # fallback to original

# ---------------- Bot Handlers ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hello! I can download YouTube and TikTok videos.\n\n"
        "Just send me a YouTube or TikTok link and I'll get the video for you!"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ℹ️ *How to use:*\n\n"
        "1. Copy a YouTube or TikTok video link\n"
        "2. Paste it here\n"
        "3. Wait for the download!\n\n"
        "*Limitations:*\n"
        f"• Max video size: {MAX_FILE_SIZE_MB}MB (Telegram limit)\n"
        "• No private or age-restricted videos\n"
        "• YouTube Shorts and TikTok supported ✅",
        parse_mode="Markdown"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()

    if not (is_youtube_url(url) or is_tiktok_url(url)):
        await update.message.reply_text("❌ Please send a valid YouTube or TikTok link.")
        return

    platform = "YouTube" if is_youtube_url(url) else "TikTok"
    msg = await update.message.reply_text(f"⏳ Downloading your {platform} video...")

    try:
        filepath = download_video(url)
        file_size_mb = os.path.getsize(filepath) / (1024 * 1024)

        # Compress if file too large
        if file_size_mb > MAX_FILE_SIZE_MB:
            await msg.edit_text(f"⚠️ Video is {file_size_mb:.1f}MB, compressing...")
            compressed_path = compress_video(filepath)
            file_size_mb = os.path.getsize(compressed_path) / (1024 * 1024)
            filepath = compressed_path
            if file_size_mb > MAX_FILE_SIZE_MB:
                await msg.edit_text(
                    f"❌ Video is still too large after compression ({file_size_mb:.1f}MB). "
                    "Try a shorter video or use /help."
                )
                os.remove(filepath)
                return

        await msg.edit_text("📤 Uploading...")

        with open(filepath, "rb") as video_file:
            await update.message.reply_video(
                video=video_file,
                caption=f"✅ Downloaded from {platform}",
                supports_streaming=True,
            )
        await msg.delete()

    except Exception as e:
        logging.error(f"Download error: {e}")
        await msg.edit_text("❌ Failed to download. The video may be private, age-restricted, or unavailable.")

    # finally:
    #     if "filepath" in locals() and os.path.exists(filepath):
    #         os.remove(filepath)

# ---------------- Main ----------------

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
