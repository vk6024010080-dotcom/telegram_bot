# bot.py
import os
import logging
import yt_dlp
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

MAX_FILE_SIZE_MB = 50  # Telegram bot API limit


def is_youtube_url(url: str) -> bool:
    return "youtube.com" in url or "youtu.be" in url


def is_tiktok_url(url: str) -> bool:
    return "tiktok.com" in url


def download_video(url: str) -> str | None:
    ydl_opts = {
        "outtmpl": f"{DOWNLOAD_DIR}/%(title)s.%(ext)s",
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        # Ensure .mp4 extension
        if not filename.endswith(".mp4"):
            filename = filename.rsplit(".", 1)[0] + ".mp4"
        return filename


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hello! I can download YouTube and TikTok videos.\n\n"
        "Just send me a YouTube or TikTok link and I'll get the video for you!"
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

        if file_size_mb > MAX_FILE_SIZE_MB:
            await msg.edit_text(
                f"⚠️ File is {file_size_mb:.1f}MB — too large for Telegram (50MB limit). "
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

    finally:
        if "filepath" in locals() and os.path.exists(filepath):
            os.remove(filepath)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ℹ️ *How to use:*\n\n"
        "1. Copy a YouTube or TikTok video link\n"
        "2. Paste it here\n"
        "3. Wait for the download!\n\n"
        "*Limitations:*\n"
        "• Max video size: 50MB (Telegram limit)\n"
        "• No private or age-restricted videos\n"
        "• YouTube Shorts and TikTok supported ✅",
        parse_mode="Markdown"
    )


def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()