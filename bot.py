from flask import Flask, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, ChatMember
from telegram.ext import (
    Application, CommandHandler, CallbackContext, CallbackQueryHandler, MessageHandler, filters
)
import asyncio
import random
import os

# --- CONFIG ---
TOKEN = '7994247686:AAHjNBsDdA1FHZWKvaxM-3vqU6HuoGirS90'
WEBHOOK_PATH = '/webhook'
PORT = int(os.environ.get('PORT', 8443))
URL = f"https://your-app-name.onrender.com{WEBHOOK_PATH}"  # 👈 اینجا بعد از ساخت Render باید "your-app-name" رو جایگزین کنی

# --- FLASK APP ---
app = Flask(__name__)

# Player names
player_names = {
    1: '01-Reza Rezaei', 2: '02-Alireza Behrouzi', 3: '03-Hamid Zakipour', 4: '04-Hossein Simin', 5: '05-Arshia Zakipour',
    6: '06-Amirabbas Zakipour', 7: '07-Hamid Fathollah', 8: '08-Hamed Rostami', 9: '09-Abbas Fathi', 10: '10-Meysam Mokarami',
    11: '11-Saeed Sadeghi', 12: '12-Amir Zakipour', 13: '13-Jamshid Yeganeh', 14: '14-Omid Soltani', 15: '15-Farshid Norouzi'
}

# Telegram bot setup
application = Application.builder().token(TOKEN).build()

# --- ADMIN CHECK ---
async def is_admin(update: Update, context: CallbackContext) -> bool:
    chat = update.effective_chat
    user_id = update.effective_user.id
    member = await context.bot.get_chat_member(chat.id, user_id)
    return member.status in [ChatMember.ADMINISTRATOR, ChatMember.OWNER]

# --- HANDLERS ---
async def start(update: Update, context: CallbackContext) -> None:
    if await is_admin(update, context):
        start_keyboard = ReplyKeyboardMarkup([['Start']], resize_keyboard=True)
        await update.message.reply_text("Press the 'Start' button to begin.", reply_markup=start_keyboard)
    else:
        await update.message.reply_text("Only group admins can use this bot.")

async def start_game(update: Update, context: CallbackContext) -> None:
    if not await is_admin(update, context):
        await update.message.reply_text("فقط مدیران گروه میتوانند یارکِشی کنند")
        return

    keyboard = [
        [InlineKeyboardButton("2 Teams", callback_data='2')],
        [InlineKeyboardButton("3 Teams", callback_data='3')],
        [InlineKeyboardButton("4 Teams", callback_data='4')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text('تعداد تیم ها رو انتخاب کنید', reply_markup=reply_markup)

async def choose_teams(update: Update, context: CallbackContext) -> None:
    query = update.callback_query
    await query.answer()

    if not await is_admin(update, context):
        await query.edit_message_text("فقط مدیران گروه میتوانند یارکِشی کنند")
        return

    num_teams = int(query.data)
    context.user_data['num_teams'] = num_teams
    await query.edit_message_text(text=f"Selected {num_teams} teams.\nتعداد کل بازیکنان را وارد کنید")
    context.user_data['waiting_for_players'] = True

async def handle_inputs(update: Update, context: CallbackContext) -> None:
    if context.user_data.get('waiting_for_players', False):
        try:
            num_players = int(update.message.text)
            if num_players < 1:
                await update.message.reply_text('Please enter a valid number of players (greater than 0).')
                return
        except ValueError:
            await update.message.reply_text('Please enter a valid number.')
            return

        context.user_data['num_players'] = num_players
        context.user_data['waiting_for_players'] = False
        context.user_data['waiting_for_absentees'] = True

        await update.message.reply_text(
            "شماره بازیکن های غایب را با فاصله وارد کنید\n"
            "عدد 0 یعنی کسی غایب نیست"
        )
        return

    if context.user_data.get('waiting_for_absentees', False):
        absentees_text = update.message.text.strip()
        try:
            absent_players = [int(x.strip()) for x in absentees_text.split()] if absentees_text != "0" else []
        except ValueError:
            await update.message.reply_text("Please enter valid numbers, separated by spaces.")
            return

        context.user_data['absent_players'] = absent_players
        context.user_data['waiting_for_absentees'] = False

        num_players = context.user_data['num_players']
        num_teams = context.user_data['num_teams']

        all_players = list(range(1, num_players + 1))
        present_players = [p for p in all_players if p not in absent_players]

        next_player_number = num_players + 1
        while len(present_players) < num_players:
            present_players.append(next_player_number)
            next_player_number += 1

        # Ensure 5 & 6 not in same team
        if 5 in present_players and 6 in present_players and num_teams >= 2:
            attempt = 0
            while attempt < 100:
                shuffled = present_players[:]
                random.shuffle(shuffled)
                teams = [[] for _ in range(num_teams)]
                for i, player in enumerate(shuffled):
                    teams[i % num_teams].append(player)
                if not any(5 in t and 6 in t for t in teams):
                    break
                attempt += 1
        else:
            random.shuffle(present_players)
            teams = [[] for _ in range(num_teams)]
            for i, player in enumerate(present_players):
                teams[i % num_teams].append(player)

        # Balance team sizes
        teams_sorted = sorted(teams, key=len, reverse=True)
        while len(teams_sorted[0]) - len(teams_sorted[-1]) > 1:
            moved_player = teams_sorted[0].pop()
            teams_sorted[-1].append(moved_player)
            teams_sorted = sorted(teams_sorted, key=len, reverse=True)

        result = "Team assignment:\n\n"
        for i, team in enumerate(teams_sorted, start=1):
            result += f"Team {i}:\n"
            team_names = [player_names.get(p, f"Player {p}") for p in team]
            result += "\n".join(team_names) + "\n\n"

        await update.message.reply_text(result)

# Add handlers
application.add_handler(CommandHandler("start", start))
application.add_handler(MessageHandler(filters.Regex('^Start$'), start_game))
application.add_handler(CallbackQueryHandler(choose_teams, pattern='^[2-4]$'))
application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_inputs))

# --- WEBHOOK ROUTES ---
@app.route(WEBHOOK_PATH, methods=['POST'])
def webhook() -> str:
    update = Update.de_json(request.get_json(force=True), application.bot)
    asyncio.run(application.process_update(update))
    return "ok", 200

@app.route('/')
def home():
    return "Bot is running via Webhook on Render.", 200

# --- START SERVER ---
if __name__ == '__main__':
    # Set webhook before running Flask app
    async def set_webhook():
        await application.bot.set_webhook(URL)
        print(f"Webhook set to: {URL}")

    asyncio.run(set_webhook())
    app.run(host='0.0.0.0', port=PORT)
