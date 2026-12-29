import os
import subprocess
import tempfile
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

MAX_BYTES = 20 * 1024 * 1024  # حد البوت في Telegram Bot API


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك في بوت رفع الجودة 1080p 🎬\n"
        "أرسل فيديو قصير (أقل من 20MB) وسأرفعه إلى 1080p مع تحسين الحدة."
    )


async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    video = msg.video or (
        msg.document
        if msg.document and msg.document.mime_type and msg.document.mime_type.startswith("video/")
        else None
    )

    if not video:
        return

    if video.file_size and video.file_size > MAX_BYTES:
        await msg.reply_text("⚠️ حجم الفيديو أكبر من الحد المسموح للبوتات (20MB). جرّب مقطعاً أصغر.")
        return

    context.user_data["pending_file_id"] = video.file_id
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✨ رفع إلى 1080p", callback_data="upscale_1080")]
    ])
    await msg.reply_text("تم استلام الفيديو. اضغط الزر لبدء التحسين:", reply_markup=keyboard)


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data != "upscale_1080":
        return

    file_id = context.user_data.get("pending_file_id")
    if not file_id:
        await query.edit_message_text("انتهت الجلسة، أرسل الفيديو من جديد.")
        return

    await query.edit_message_text("⏳ جاري تحميل الفيديو ورفعه إلى 1080p...")

    with tempfile.TemporaryDirectory() as tmpdir:
        in_path = os.path.join(tmpdir, "input.mp4")
        out_path = os.path.join(tmpdir, "output_1080p.mp4")

        tg_file = await context.bot.get_file(file_id)
        await tg_file.download_to_drive(custom_path=in_path)

        cmd = [
            "ffmpeg",
            "-y",
            "-i", in_path,
            "-vf", "scale=-2:1080:flags=lanczos,unsharp=5:5:0.8:3:3:0.4",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "20",
            "-c:a", "aac",
            "-b:a", "128k",
            out_path,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not os.path.exists(out_path):
            await query.edit_message_text("❌ حدث خطأ أثناء معالجة الفيديو بـ ffmpeg.")
            return

        with open(out_path, "rb") as f:
            await query.message.reply_video(video=f, caption="✅ تم رفع الجودة إلى 1080p")

    await query.edit_message_text("✅ اكتملت المعالجة.")


def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN غير موجود في متغيرات البيئة.")

    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, handle_video))
    app.add_handler(CallbackQueryHandler(on_button))
    app.run_polling()


if __name__ == "__main__":
    main()
