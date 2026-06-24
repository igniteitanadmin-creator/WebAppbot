"""
Agape EduMate Bot — Agape Christian School, Malaba
Telegram bot for P1–P7 learning resources (Uganda NCDC Curriculum)
"""

import os
import sqlite3
import logging
from datetime import datetime
from dotenv import load_dotenv
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    BotCommand, WebAppInfo
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ConversationHandler, ContextTypes, filters
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()]
DB_PATH = os.getenv("DB_PATH", "edumate.db")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")  # e.g. https://your-domain.com/webapp/index.html

# ── Conversation states ─────────────────────────────────────────────────────
(
    UPLOAD_CLASS, UPLOAD_SUBJECT, UPLOAD_TOPIC, UPLOAD_FILE,
    DELETE_CONFIRM
) = range(5)

# ── Curriculum data ──────────────────────────────────────────────────────────
CLASSES = ["P1", "P2", "P3", "P4", "P5", "P6", "P7"]

SUBJECTS = {
    "P1": ["Literacy I", "Literacy II", "Numeracy", "Religious Education", "Creative Arts & PE"],
    "P2": ["Literacy I", "Literacy II", "Numeracy", "Religious Education", "Creative Arts & PE"],
    "P3": ["English", "Mathematics", "Integrated Science & SST", "Religious Education", "Creative Arts & PE"],
    "P4": ["English", "Mathematics", "Science", "Social Studies", "CRE/IRE", "Creative Arts & Technology"],
    "P5": ["English", "Mathematics", "Science", "Social Studies", "CRE/IRE", "Creative Arts & Technology"],
    "P6": ["English", "Mathematics", "Science", "Social Studies", "CRE/IRE", "Creative Arts & Technology"],
    "P7": ["English", "Mathematics", "Science", "Social Studies", "CRE/IRE", "Creative Arts & Technology"],
}


# ── Database ─────────────────────────────────────────────────────────────────
def get_conn():
    return sqlite3.connect(DB_PATH)


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS resources (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                class       TEXT NOT NULL,
                subject     TEXT NOT NULL,
                topic       TEXT NOT NULL,
                file_id     TEXT NOT NULL,
                file_name   TEXT,
                file_type   TEXT,
                uploaded_by INTEGER,
                created_at  TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS users (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                first_name  TEXT,
                last_name   TEXT,
                first_seen  TEXT DEFAULT (datetime('now')),
                last_active TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS downloads (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER,
                resource_id   INTEGER,
                downloaded_at TEXT DEFAULT (datetime('now'))
            );
        """)


def upsert_user(user):
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT user_id FROM users WHERE user_id=?", (user.id,)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE users SET last_active=datetime('now'), username=?, first_name=?, last_name=? WHERE user_id=?",
                (user.username, user.first_name, user.last_name, user.id)
            )
        else:
            conn.execute(
                "INSERT INTO users (user_id, username, first_name, last_name) VALUES (?,?,?,?)",
                (user.id, user.username, user.first_name, user.last_name)
            )


def log_download(user_id, resource_id):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO downloads (user_id, resource_id) VALUES (?,?)",
            (user_id, resource_id)
        )


def get_resources(class_name, subject):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, topic, file_name, file_type, created_at FROM resources "
            "WHERE class=? AND subject=? ORDER BY created_at DESC",
            (class_name, subject)
        ).fetchall()
    return rows


def get_resource(resource_id):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM resources WHERE id=?", (resource_id,)
        ).fetchone()


def add_resource(class_name, subject, topic, file_id, file_name, file_type, uploaded_by):
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO resources (class, subject, topic, file_id, file_name, file_type, uploaded_by) "
            "VALUES (?,?,?,?,?,?,?)",
            (class_name, subject, topic, file_id, file_name, file_type, uploaded_by)
        )
        return cur.lastrowid


def delete_resource(resource_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM resources WHERE id=?", (resource_id,))
        conn.execute("DELETE FROM downloads WHERE resource_id=?", (resource_id,))


def get_stats():
    with get_conn() as conn:
        total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total_resources = conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        total_downloads = conn.execute("SELECT COUNT(*) FROM downloads").fetchone()[0]
        top_files = conn.execute("""
            SELECT r.topic, r.class, r.subject, COUNT(d.id) as dl
            FROM resources r
            LEFT JOIN downloads d ON r.id = d.resource_id
            GROUP BY r.id ORDER BY dl DESC LIMIT 5
        """).fetchall()
    return total_users, total_resources, total_downloads, top_files


def get_all_users():
    with get_conn() as conn:
        return conn.execute("SELECT user_id FROM users").fetchall()


def get_resources_for_api(class_name=None, subject=None):
    """Used by the web app API."""
    with get_conn() as conn:
        if class_name and subject:
            rows = conn.execute(
                "SELECT id, class, subject, topic, file_name, file_type, created_at "
                "FROM resources WHERE class=? AND subject=? ORDER BY created_at DESC",
                (class_name, subject)
            ).fetchall()
        elif class_name:
            rows = conn.execute(
                "SELECT id, class, subject, topic, file_name, file_type, created_at "
                "FROM resources WHERE class=? ORDER BY created_at DESC",
                (class_name,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, class, subject, topic, file_name, file_type, created_at "
                "FROM resources ORDER BY created_at DESC"
            ).fetchall()
    return rows


# ── Helpers ───────────────────────────────────────────────────────────────────
def is_admin(user_id):
    return user_id in ADMIN_IDS


def class_keyboard():
    buttons = [InlineKeyboardButton(c, callback_data=f"class:{c}") for c in CLASSES]
    rows = [buttons[i:i+4] for i in range(0, len(buttons), 4)]
    return InlineKeyboardMarkup(rows)


def subject_keyboard(class_name):
    subs = SUBJECTS.get(class_name, [])
    buttons = [InlineKeyboardButton(s, callback_data=f"subject:{class_name}:{s}") for s in subs]
    rows = [buttons[i:i+2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("⬅️ Back", callback_data="back:classes")])
    return InlineKeyboardMarkup(rows)


def resources_keyboard(resources, class_name, subject):
    rows = []
    for r in resources:
        rid, topic, fname, ftype, created = r
        icon = "📄" if ftype == "document" else "🖼️" if ftype == "photo" else "📎"
        rows.append([InlineKeyboardButton(f"{icon} {topic}", callback_data=f"dl:{rid}")])
    rows.append([InlineKeyboardButton("⬅️ Back", callback_data=f"back:subjects:{class_name}")])
    return InlineKeyboardMarkup(rows)


# ── /start ────────────────────────────────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    upsert_user(user)

    greeting = (
        f"👋 Welcome, {user.first_name}!\n\n"
        "📚 *Agape EduMate* — Agape Christian School, Malaba\n\n"
        "Get notes, revision papers & study resources for P1–P7.\n\n"
        "Choose your class to get started 👇"
    )

    buttons = [[]]
    if WEBAPP_URL:
        buttons = [
            [InlineKeyboardButton("📱 Open Study Portal", web_app=WebAppInfo(url=WEBAPP_URL))],
            [InlineKeyboardButton("📂 Browse by Class", callback_data="browse:classes")],
        ]
    else:
        buttons = [[InlineKeyboardButton("📂 Browse by Class", callback_data="browse:classes")]]

    await update.message.reply_text(
        greeting,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


# ── Browse flow ───────────────────────────────────────────────────────────────
async def cb_browse_classes(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "📚 *Select your class:*",
        parse_mode="Markdown",
        reply_markup=class_keyboard()
    )


async def cb_class_selected(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    class_name = query.data.split(":")[1]
    ctx.user_data["class"] = class_name
    await query.edit_message_text(
        f"📘 *{class_name} — Select a subject:*",
        parse_mode="Markdown",
        reply_markup=subject_keyboard(class_name)
    )


async def cb_subject_selected(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    _, class_name, subject = query.data.split(":", 2)
    ctx.user_data["class"] = class_name
    ctx.user_data["subject"] = subject

    resources = get_resources(class_name, subject)
    if not resources:
        await query.edit_message_text(
            f"😔 No resources yet for *{class_name} {subject}*.\n\nCheck back soon!",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅️ Back", callback_data=f"back:subjects:{class_name}")]
            ])
        )
        return

    await query.edit_message_text(
        f"📂 *{class_name} — {subject}*\n\nChoose a resource to download:",
        parse_mode="Markdown",
        reply_markup=resources_keyboard(resources, class_name, subject)
    )


async def cb_download(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("📥 Sending file...")
    resource_id = int(query.data.split(":")[1])
    resource = get_resource(resource_id)

    if not resource:
        await query.edit_message_text("❌ Resource not found. It may have been deleted.")
        return

    rid, class_name, subject, topic, file_id, file_name, file_type, uploaded_by, created_at = resource
    log_download(query.from_user.id, resource_id)

    caption = f"📚 *{topic}*\n🏫 {class_name} — {subject}\n\n_Agape EduMate • Agape Christian School_"

    try:
        if file_type == "photo":
            await ctx.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=file_id,
                caption=caption,
                parse_mode="Markdown"
            )
        elif file_type == "document":
            await ctx.bot.send_document(
                chat_id=query.message.chat_id,
                document=file_id,
                caption=caption,
                parse_mode="Markdown"
            )
        else:
            await ctx.bot.send_document(
                chat_id=query.message.chat_id,
                document=file_id,
                caption=caption,
                parse_mode="Markdown"
            )
    except Exception as e:
        logger.error(f"Send error: {e}")
        await query.message.reply_text("❌ Could not send file. Please try again later.")


# ── Back navigation ───────────────────────────────────────────────────────────
async def cb_back(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")

    if parts[1] == "classes":
        await query.edit_message_text(
            "📚 *Select your class:*",
            parse_mode="Markdown",
            reply_markup=class_keyboard()
        )
    elif parts[1] == "subjects" and len(parts) >= 3:
        class_name = parts[2]
        await query.edit_message_text(
            f"📘 *{class_name} — Select a subject:*",
            parse_mode="Markdown",
            reply_markup=subject_keyboard(class_name)
        )


# ── Admin: /upload wizard ─────────────────────────────────────────────────────
async def cmd_upload(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return ConversationHandler.END

    await update.message.reply_text(
        "📤 *Upload Wizard — Step 1/4*\n\nSelect the class for this resource:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton(c, callback_data=f"uclass:{c}")] for c in CLASSES]
        )
    )
    return UPLOAD_CLASS


async def upload_class(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    class_name = query.data.split(":")[1]
    ctx.user_data["u_class"] = class_name

    subs = SUBJECTS.get(class_name, [])
    await query.edit_message_text(
        f"📤 *Upload Wizard — Step 2/4*\n\n{class_name} — Select subject:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton(s, callback_data=f"usubject:{s}")] for s in subs]
        )
    )
    return UPLOAD_SUBJECT


async def upload_subject(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    subject = query.data.split(":", 1)[1]
    ctx.user_data["u_subject"] = subject

    await query.edit_message_text(
        f"📤 *Upload Wizard — Step 3/4*\n\n*{ctx.user_data['u_class']} — {subject}*\n\n"
        "Type the topic name (e.g. `Chapter 2: The Solar System`):",
        parse_mode="Markdown"
    )
    return UPLOAD_TOPIC


async def upload_topic(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["u_topic"] = update.message.text.strip()
    await update.message.reply_text(
        f"📤 *Upload Wizard — Step 4/4*\n\n"
        f"Class: *{ctx.user_data['u_class']}*\n"
        f"Subject: *{ctx.user_data['u_subject']}*\n"
        f"Topic: *{ctx.user_data['u_topic']}*\n\n"
        "Now send the file (PDF, Word doc, or image):",
        parse_mode="Markdown"
    )
    return UPLOAD_FILE


async def upload_file(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    file_id = file_name = file_type = None

    if msg.document:
        file_id = msg.document.file_id
        file_name = msg.document.file_name
        file_type = "document"
    elif msg.photo:
        file_id = msg.photo[-1].file_id
        file_name = "image.jpg"
        file_type = "photo"
    else:
        await msg.reply_text("❌ Please send a file (PDF, Word doc, or image).")
        return UPLOAD_FILE

    class_name = ctx.user_data["u_class"]
    subject = ctx.user_data["u_subject"]
    topic = ctx.user_data["u_topic"]

    rid = add_resource(class_name, subject, topic, file_id, file_name, file_type, msg.from_user.id)

    await msg.reply_text(
        f"✅ *Resource uploaded successfully!*\n\n"
        f"📚 ID: `{rid}`\n"
        f"🏫 {class_name} — {subject}\n"
        f"📄 {topic}\n"
        f"📎 {file_name}",
        parse_mode="Markdown"
    )
    ctx.user_data.clear()
    return ConversationHandler.END


async def upload_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Upload cancelled.")
    ctx.user_data.clear()
    return ConversationHandler.END


# ── Admin: /list ──────────────────────────────────────────────────────────────
async def cmd_list(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return

    args = ctx.args
    if len(args) < 2:
        await update.message.reply_text(
            "Usage: `/list P4 Mathematics`", parse_mode="Markdown"
        )
        return

    class_name = args[0].upper()
    subject = " ".join(args[1:])
    resources = get_resources(class_name, subject)

    if not resources:
        await update.message.reply_text(f"No resources for {class_name} {subject}.")
        return

    lines = [f"📂 *{class_name} — {subject}* ({len(resources)} files)\n"]
    for r in resources:
        rid, topic, fname, ftype, created = r
        lines.append(f"`[{rid}]` {topic} _{fname}_")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ── Admin: /delete ────────────────────────────────────────────────────────────
async def cmd_delete(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return

    args = ctx.args
    if not args or not args[0].isdigit():
        await update.message.reply_text("Usage: `/delete 12`", parse_mode="Markdown")
        return

    resource_id = int(args[0])
    resource = get_resource(resource_id)

    if not resource:
        await update.message.reply_text(f"❌ No resource found with ID {resource_id}.")
        return

    rid, class_name, subject, topic, *_ = resource
    delete_resource(resource_id)
    await update.message.reply_text(
        f"🗑️ Deleted: `[{rid}]` *{topic}* ({class_name} — {subject})",
        parse_mode="Markdown"
    )


# ── Admin: /stats ─────────────────────────────────────────────────────────────
async def cmd_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return

    total_users, total_resources, total_downloads, top_files = get_stats()

    lines = [
        "📊 *Agape EduMate — Stats*\n",
        f"👥 Users: *{total_users}*",
        f"📚 Resources: *{total_resources}*",
        f"📥 Downloads: *{total_downloads}*\n",
        "🏆 *Top Downloaded:*"
    ]
    for topic, class_name, subject, dl in top_files:
        lines.append(f"  • {topic} ({class_name} {subject}) — {dl} downloads")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ── Admin: /broadcast ─────────────────────────────────────────────────────────
async def cmd_broadcast(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Admin only.")
        return

    if not ctx.args:
        await update.message.reply_text("Usage: `/broadcast Your message here`", parse_mode="Markdown")
        return

    message = " ".join(ctx.args)
    users = get_all_users()
    sent = failed = 0

    for (user_id,) in users:
        try:
            await ctx.bot.send_message(
                chat_id=user_id,
                text=f"📢 *Agape EduMate Announcement*\n\n{message}",
                parse_mode="Markdown"
            )
            sent += 1
        except Exception:
            failed += 1

    await update.message.reply_text(
        f"📢 Broadcast complete!\n✅ Sent: {sent}\n❌ Failed: {failed}"
    )


# ── /help ─────────────────────────────────────────────────────────────────────
async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (
        "📚 *Agape EduMate Help*\n\n"
        "*For Students:*\n"
        "• /start — Browse and download resources\n"
        "• /help — Show this message\n"
    )
    if is_admin(user.id):
        text += (
            "\n*For Admins:*\n"
            "• /upload — Upload a new resource\n"
            "• /list P4 Mathematics — List resources\n"
            "• /delete 12 — Delete resource by ID\n"
            "• /stats — View usage statistics\n"
            "• /broadcast message — Send to all users\n"
        )
    await update.message.reply_text(text, parse_mode="Markdown")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    init_db()

    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN not set in .env")

    app = Application.builder().token(BOT_TOKEN).build()

    # Upload conversation
    upload_conv = ConversationHandler(
        entry_points=[CommandHandler("upload", cmd_upload)],
        states={
            UPLOAD_CLASS:   [CallbackQueryHandler(upload_class, pattern=r"^uclass:")],
            UPLOAD_SUBJECT: [CallbackQueryHandler(upload_subject, pattern=r"^usubject:")],
            UPLOAD_TOPIC:   [MessageHandler(filters.TEXT & ~filters.COMMAND, upload_topic)],
            UPLOAD_FILE:    [MessageHandler(filters.Document.ALL | filters.PHOTO, upload_file)],
        },
        fallbacks=[CommandHandler("cancel", upload_cancel)],
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("list", cmd_list))
    app.add_handler(CommandHandler("delete", cmd_delete))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("broadcast", cmd_broadcast))
    app.add_handler(upload_conv)

    # Browse callbacks
    app.add_handler(CallbackQueryHandler(cb_browse_classes, pattern=r"^browse:classes$"))
    app.add_handler(CallbackQueryHandler(cb_class_selected, pattern=r"^class:"))
    app.add_handler(CallbackQueryHandler(cb_subject_selected, pattern=r"^subject:"))
    app.add_handler(CallbackQueryHandler(cb_download, pattern=r"^dl:"))
    app.add_handler(CallbackQueryHandler(cb_back, pattern=r"^back:"))

    logger.info("🤖 Agape EduMate Bot is live. Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    main()
