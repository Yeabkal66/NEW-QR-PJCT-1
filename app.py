import os
import uuid
from flask import Flask, render_template, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

# ===================
# CONFIG
# ===================
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

app = Flask(__name__)

# Storage: {event_id: {"title": str, "files": [file_links]}}
EVENTS = {}
CURRENT_EVENT = {}

# ===================
# TELEGRAM BOT
# ===================
telegram_app = Application.builder().token(BOT_TOKEN).build()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ You are not authorized.")
        return

    keyboard = [[InlineKeyboardButton("➕ New Event", callback_data="new_event")]]
    await update.message.reply_text("Welcome, Admin! 🎉", reply_markup=InlineKeyboardMarkup(keyboard))

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "new_event":
        event_id = str(uuid.uuid4())[:8]
        EVENTS[event_id] = {"title": f"Event {event_id}", "files": []}
        CURRENT_EVENT[update.effective_user.id] = event_id
        await query.edit_message_text("📸 Send me photos/videos for this event.\nWhen finished, press /done")

async def save_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID or user_id not in CURRENT_EVENT:
        return

    event_id = CURRENT_EVENT[user_id]
    file_id = None

    if update.message.photo:
        file_id = update.message.photo[-1].file_id
    elif update.message.video:
        file_id = update.message.video.file_id

    if file_id:
        EVENTS[event_id]["files"].append(file_id)
        await update.message.reply_text("✅ Saved!")

async def done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID or user_id not in CURRENT_EVENT:
        return

    event_id = CURRENT_EVENT.pop(user_id)
    link = f"https://{os.getenv('RENDER_EXTERNAL_HOSTNAME')}/event/{event_id}"
    await update.message.reply_text(f"🎉 Event created!\nHere’s your link:\n{link}")

# ===================
# FLASK ROUTES
# ===================
@app.route("/")
def home():
    return render_template("index.html", events=EVENTS)

@app.route("/event/<event_id>")
def event(event_id):
    if event_id not in EVENTS:
        return "❌ Event not found", 404
    return render_template("gallery.html", event=EVENTS[event_id])

# ===================
# RUN BOT + APP
# ===================
def run_bot():
    telegram_app.add_handler(CommandHandler("start", start))
    telegram_app.add_handler(CommandHandler("done", done))
    telegram_app.add_handler(CallbackQueryHandler(button_handler))
    telegram_app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO, save_file))
    telegram_app.run_polling()

if __name__ == "__main__":
    import threading
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
