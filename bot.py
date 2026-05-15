import sqlite3
from datetime import time as dtime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    MessageHandler,
    filters,
)


conn = sqlite3.connect("database.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS habits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    habit TEXT,
    completed INTEGER DEFAULT 0,
    streak INTEGER DEFAULT 0,
    total_completed INTEGER DEFAULT 0
)
""")

conn.commit()


user_state = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    keyboard = [
        [InlineKeyboardButton("➕ Add Habit", callback_data="add")],
        [InlineKeyboardButton("📋 My Habits", callback_data="list")],
        [InlineKeyboardButton("🔥 Stats", callback_data="stats")],
        [InlineKeyboardButton("⏰ Set Reminder", callback_data="remind")],
        [InlineKeyboardButton("🔄 Reset Today", callback_data="reset")],
    ]

    await update.message.reply_text(
        "🔥 <b>Habit Tracker App</b>\n\nChoose option:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="HTML"
    )


async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    data = query.data


    if data == "add":
        user_state[user_id] = "ADDING"
        await query.message.reply_text("✍️ Send your new habit:")


    elif data == "list":
        cursor.execute("SELECT id, habit, completed, streak FROM habits WHERE user_id=?", (user_id,))
        rows = cursor.fetchall()

        if not rows:
            await query.message.reply_text("No habits yet.")
            return

        for h_id, habit, completed, streak in rows:
            status = "✅" if completed else "❌"

            keyboard = [[
                InlineKeyboardButton("✔ Done", callback_data=f"done_{h_id}"),
                InlineKeyboardButton("🗑 Delete", callback_data=f"del_{h_id}")
            ]]

            await query.message.reply_text(
                f"ID: {h_id}\n{habit}\n{status} | 🔥 {streak}",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

    elif data == "stats":
        cursor.execute("""
            SELECT COUNT(*), SUM(total_completed), MAX(streak)
            FROM habits WHERE user_id=?
        """, (user_id,))

        c, total, best = cursor.fetchone()

        await query.message.reply_text(
            f"📊 Stats\nHabits: {c or 0}\nTotal: {total or 0}\nBest streak: {best or 0}"
        )


    elif data == "reset":
        cursor.execute("UPDATE habits SET completed=0 WHERE user_id=?", (user_id,))
        conn.commit()
        await query.message.reply_text("🔄 Reset done")

    elif data.startswith("done_"):
        hid = int(data.split("_")[1])

        cursor.execute("SELECT completed, streak, total_completed FROM habits WHERE id=?", (hid,))
        row = cursor.fetchone()

        if row:
            completed, streak, total = row

            if not completed:
                streak += 1
                total += 1

                cursor.execute("""
                    UPDATE habits
                    SET completed=1, streak=?, total_completed=?
                    WHERE id=?
                """, (streak, total, hid))

                conn.commit()

                await query.message.reply_text(f"🔥 Done! Streak: {streak}")

    elif data.startswith("del_"):
        hid = int(data.split("_")[1])

        cursor.execute("DELETE FROM habits WHERE id=?", (hid,))
        conn.commit()

        await query.message.reply_text("🗑 Deleted")

    elif data == "remind":
        user_state[user_id] = "REMIND_ID"
        await query.message.reply_text("📌 Send habit ID for reminder:")

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text

    state = user_state.get(user_id)


    if state == "ADDING":
        cursor.execute(
            "INSERT INTO habits (user_id, habit) VALUES (?, ?)",
            (user_id, text)
        )
        conn.commit()

        user_state.pop(user_id, None)
        await update.message.reply_text("✅ Habit added!")

    elif state == "REMIND_ID":
        user_state[user_id] = {"step": "REMIND_TIME", "habit_id": text}
        await update.message.reply_text("⏰ Send time HH:MM")


    elif isinstance(state, dict) and state.get("step") == "REMIND_TIME":
        try:
            hour, minute = map(int, text.split(":"))
            hid = state["habit_id"]

            cursor.execute("SELECT habit FROM habits WHERE id=? AND user_id=?", (hid, user_id))
            row = cursor.fetchone()

            if not row:
                await update.message.reply_text("Habit not found")
                return

            habit = row[0]

            context.job_queue.run_daily(
                lambda ctx: ctx.bot.send_message(user_id, f"⏰ {habit}"),
                time=dtime(hour=hour, minute=minute),
            )

            conn.commit()

            user_state.pop(user_id, None)
            await update.message.reply_text("⏰ Reminder set!")

        except:
            await update.message.reply_text("Format HH:MM")

def main():
    app = Application.builder().token("8717098178:AAEwH4dzMY2I8I4dMnLIXH8SfDuSfj27utg").build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("Bot running...")
    app.run_polling()


if __name__ == "__main__":
    main()