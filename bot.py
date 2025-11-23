import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)
from google.cloud import firestore

# ---------------- Firestore ----------------
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "serviceAccountKey.json"
db = firestore.Client()

# ---------------- States ----------------
WAITING_MEDIA = 1
WAITING_TITLE = 2
user_states: dict[int, dict] = {}

# ---------------- /start ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.collection("users").document(str(user.id)).set({
        "id": user.id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name
    }, merge=True)

    keyboard = [
        [InlineKeyboardButton("📤 Upload", callback_data='upload')],
        [InlineKeyboardButton("📁 Get File", callback_data='get_file')],
        [InlineKeyboardButton("❓ Help", callback_data='help')]
    ]
    await update.message.reply_text(
        f"Hello {user.first_name}! Welcome to FileNest Bot.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ---------------- Button Handler ----------------
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    match query.data:
        case "upload":
            await query.message.reply_text("Send me the media you want to upload.")
            user_states[user_id] = {"state": WAITING_MEDIA}
        case "get_file":
            files_ref = db.collection("files").where("userId", "==", user_id)
            files = list(files_ref.stream())
            if not files:
                await query.message.reply_text("You have no files uploaded yet.")
                return
            buttons = [[InlineKeyboardButton(f.to_dict()['title'], callback_data=f"get_{f.id}")] for f in files]
            await query.message.reply_text("Your files:", reply_markup=InlineKeyboardMarkup(buttons))
        case data if data.startswith("get_"):
            file_id = query.data[4:]
            doc = db.collection("files").document(file_id).get()
            if doc.exists:
                data = doc.to_dict()
                await context.bot.forward_message(
                    chat_id=user_id,
                    from_chat_id=user_id,
                    message_id=data["message_id"]
                )
            else:
                await query.message.reply_text("File not found.")
        case "help":
            await query.message.reply_text("Use 📤 Upload to send media and 📁 Get File to retrieve your files.")

# ---------------- Handle Media ----------------
async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in user_states:
        state = user_states[user_id]["state"]
        if state == WAITING_MEDIA:
            user_states[user_id]["file_message_id"] = update.message.message_id
            user_states[user_id]["state"] = WAITING_TITLE
            await update.message.reply_text("Now send me a title for this media.")
        elif state == WAITING_TITLE:
            title = update.message.text
            file_message_id = user_states[user_id]["file_message_id"]
            db.collection("files").add({
                "userId": user_id,
                "message_id": file_message_id,
                "title": title
            })
            await update.message.reply_text(f"File saved with title: {title}")
            del user_states[user_id]
    else:
        await update.message.reply_text("Please use the buttons to start uploading.")

# ---------------- Main ----------------
async def main():
    BOT_TOKEN = "8379410280:AAEDoWE_5iDlJkjswpAz4lstPIuTc6NxSug"
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.ALL, handle_media))

    print("✅ Bot is running successfully...")
    await app.run_polling()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())