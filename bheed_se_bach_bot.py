"""
🐑 BHEED SE BACH — Telegram group game (4 se 15 players)

Concept:
  Har round ek sawaal + kuch options aate hain. Sab chupke se button dabake
  ek option chunte hain. Jis option pe SABSE ZYADA log gaye, un sabka 1 ❤️ katta hai.
  Akele kisi option pe ho to 🛡 shield milti hai. Har 3rd round ULTA hota hai:
  sabse KAM logon wala option haarta hai. Group chat me bluff karo, logon ko
  galat option pe bhejo. Last bacha player jeetta hai.

Setup:
  1. pip install "python-telegram-bot==21.*"
  2. Telegram par @BotFather se /newbot karke token lo
  3. Token set karo:
       Linux/Mac:  export BOT_TOKEN="your_token"
       Windows:    set BOT_TOKEN=your_token
  4. python bheed_se_bach_bot.py
  5. Bot ko group me add karo aur /newgame likho

Commands:
  /newgame  - lobby banao
  /rules    - rules dikhao
  /cancel   - game band karo (host ya group admin)
"""

import asyncio
import html
import logging
import os
import random

from telegram import InlineKeyboardButton as Btn
from telegram import InlineKeyboardMarkup as Kb
from telegram import Update
from telegram.constants import ChatType, ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    Defaults,
)
from telegram.helpers import mention_html

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("bheed")

BOT_TOKEN = os.getenv("BOT_TOKEN")

MIN_P, MAX_P = 4, 15
LOBBY_TIME = 120      # lobby kitni der khula rahe (seconds)
PICK_TIME = 30        # har round me chunne ka time
MAX_ROUNDS = 12
START_LIVES = 3
LETTERS = "ABCD"

QUESTIONS = [
    ("Sabse best chai ka time?", ["Subah uthte hi", "Shaam 5 baje", "Raat 2 baje", "Chai nahi, coffee"]),
    ("Zombie apocalypse me kya uthaoge?", ["Cricket bat", "Frying pan", "Phone charger", "Mummy ki chappal"]),
    ("Exam se ek raat pehle tum?", ["Padhai", "Reels", "Bhagwan se deal", "Sona"]),
    ("Best Maggi kab lagti hai?", ["Baarish me", "Raat 3 baje", "Hostel me", "Pahadon me"]),
    ("Achanak paise mile, pehle kya?", ["Naya phone", "Bike/Car", "Trip", "Bank me rakh do"]),
    ("Group trip ka sabse bada problem?", ["Plan cancel", "Paisa", "Late aane wala dost", "Photos nahi milti"]),
    ("Kaunsi superpower chahiye?", ["Invisible hona", "Udna", "Time rokna", "Mind reading"]),
    ("Sabse best snack?", ["Samosa", "Momos", "Pani puri", "Vada pav"]),
    ("Teacher ne class me naam bulaya, tum?", ["Present sir", "Kya hua?", "Main nahi tha", "Bench ke neeche"]),
    ("Weekend plan?", ["Sona", "Ghoomna", "Gaming", "Kuch nahi"]),
    ("Sabse annoying notification?", ["Data khatam", "Group me 999+", "Mummy ka call", "Update available"]),
    ("Kis cheez ke bina jeena mushkil?", ["Wifi", "Chai", "Music", "Neend"]),
    ("Pehli date pe kahan?", ["Cafe", "Movie", "Street food", "Ghar pe movie"]),
    ("Gaming me tum?", ["Pro", "Noob", "Rage quit", "Sirf dekhta hoon"]),
    ("Sabse dangerous jaanwar?", ["Chhipkali", "Cockroach", "Machhar", "Gali ka kutta"]),
    ("Lottery me 1 crore lage, pehla kaam?", ["Kisi ko nahi batana", "Party", "Naukri chhod do", "Mummy ko de do"]),
    ("Best season?", ["Garmi", "Sardi", "Baarish", "Exam season 💀"]),
    ("Kaunsa dost sabse useful?", ["Notes wala", "Paise wala", "Bike wala", "Gyaan wala"]),
    ("Phone 1% pe hai, kisko msg?", ["Mummy", "Best friend", "Crush", "Kisi ko nahi"]),
    ("Raat ko ajeeb awaaz aaye to?", ["Check karna", "Kambal me chhupna", "Dusron ko uthana", "Gaana chala do"]),
    ("Breakfast me kya?", ["Paratha", "Poha", "Bread omelette", "Skip"]),
    ("Kahan ghoomne jaana hai?", ["Goa", "Manali", "Dubai", "Ghar pe hi"]),
    ("Sabse bekaar subject?", ["Maths", "History", "Chemistry", "Sab"]),
    ("Ek din ke PM bano to?", ["Chhutti declare", "Free wifi", "Exam band", "Sabko pizza"]),
    ("Movie me tum kaun?", ["Hero", "Villain", "Comedian", "Background extra"]),
]

RULES = (
    "🐑 <b>Bheed Se Bach — Rules</b>\n\n"
    "Har round ek sawaal aur kuch options aate hain. Button dabake <b>chupke se</b> ek option chuno. "
    "Kisi ko pata nahi chalega tumne kya chuna, jab tak result na aaye.\n\n"
    "• Jis option pe <b>sabse zyada log</b> gaye, un sabka 1 ❤️ katega\n"
    "• Kisi option pe <b>akele</b> ho to 🛡 shield milegi (agli baar ek ❤️ bachayegi)\n"
    "• Kuch nahi chuna? 1 ❤️ gaya\n"
    "• Har 3rd round 🔄 <b>ULTA ROUND</b>: sabse <b>kam</b> logon wala option haarega\n"
    f"• Sabko {START_LIVES} ❤️. Last bacha player jeetega. "
    f"{MAX_ROUNDS} rounds ke baad sabse zyada ❤️ wala jeetega.\n\n"
    "Group me baat karo, bluff karo, logon ko galat option pe bhejo 😈"
)

games = {}  # chat_id -> Game


class Game:
    def __init__(self, chat_id, host_id):
        self.chat_id = chat_id
        self.host_id = host_id
        self.players = {}       # uid -> first name
        self.lives = {}
        self.shields = set()
        self.phase = "lobby"
        self.lobby_msg_id = None
        self.task = None
        self.round = 0
        self.picks = {}         # uid -> option index
        self.alive_now = set()
        self.done = None
        self.round_msg_id = None
        self.round_text = ""
        self.round_kb = None

    def name(self, uid):
        return mention_html(uid, self.players[uid])

    def alive(self):
        return [u for u in self.players if self.lives.get(u, 0) > 0]

    def status(self, uid):
        lives = self.lives[uid]
        hearts = "❤️" * lives + "🖤" * (START_LIVES - lives)
        return hearts + (" 🛡" if uid in self.shields else "")


# ---------- helpers ----------

async def safe_edit(bot, chat_id, msg_id, text, kb=None):
    try:
        await bot.edit_message_text(text, chat_id=chat_id, message_id=msg_id, reply_markup=kb)
    except BadRequest:
        pass


def lobby_kb(chat_id):
    return Kb([
        [Btn("✋ Join", callback_data=f"join|{chat_id}"),
         Btn("🚪 Leave", callback_data=f"leave|{chat_id}")],
        [Btn("▶️ Start", callback_data=f"start|{chat_id}")],
    ])


def lobby_text(g):
    names = "\n".join(f"{i}. {g.name(u)}" for i, u in enumerate(g.players, 1)) or "<i>Abhi koi nahi</i>"
    return (
        f"🐑 <b>Bheed Se Bach — Lobby</b>\n\n"
        f"Players ({len(g.players)}/{MAX_P}):\n{names}\n\n"
        f"Kam se kam {MIN_P} players chahiye. Host ▶️ Start dabaye, "
        f"warna {LOBBY_TIME}s baad auto-start.\nRules: /rules"
    )


def render_round(g):
    return g.round_text + f"\n\n✍️ Chun liya: {len(g.picks)}/{len(g.alive_now)}"


def begin(app, g):
    if g.task:
        g.task.cancel()
    g.phase = "starting"
    g.task = app.create_task(run_game(app.bot, g))


# ---------- game flow ----------

async def lobby_timer(app, g):
    await asyncio.sleep(LOBBY_TIME)
    if g.phase != "lobby":
        return
    if len(g.players) >= MIN_P:
        g.task = None
        begin(app, g)
    else:
        games.pop(g.chat_id, None)
        await safe_edit(app.bot, g.chat_id, g.lobby_msg_id,
                        f"⌛ Lobby band ho gayi. {MIN_P} players nahi aaye.\nDobara: /newgame")


async def run_game(bot, g):
    try:
        await safe_edit(bot, g.chat_id, g.lobby_msg_id, lobby_text(g) + "\n\n✅ <b>Game shuru!</b>")
        g.lives = {u: START_LIVES for u in g.players}
        await bot.send_message(g.chat_id, RULES)
        await asyncio.sleep(6)

        qs = random.sample(QUESTIONS, len(QUESTIONS))
        while True:
            alive = g.alive()
            if len(alive) <= 1 or g.round >= MAX_ROUNDS:
                break
            g.round += 1
            await play_round(bot, g, alive, qs[(g.round - 1) % len(qs)])
            await asyncio.sleep(5)

        await announce_winner(bot, g)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        log.exception("Game error")
        await bot.send_message(g.chat_id, f"⚠️ Error aaya, game band: {html.escape(str(e))}")
    finally:
        if games.get(g.chat_id) is g:
            games.pop(g.chat_id)


async def play_round(bot, g, alive, question):
    ulta = g.round % 3 == 0
    q_text, opts = question
    n = max(2, min(4, len(alive) - 1))  # options kam rakho taaki bheed bane
    opts = opts[:n]

    g.picks = {}
    g.alive_now = set(alive)
    g.done = asyncio.Event()
    g.phase = "pick"

    head = "🔄 <b>ULTA ROUND!</b> Sabse KAM logon wala option haarega.\n" if ulta else ""
    opt_lines = "\n".join(f"<b>{LETTERS[i]}.</b> {html.escape(o)}" for i, o in enumerate(opts))
    g.round_text = (
        f"🎯 <b>Round {g.round}/{MAX_ROUNDS}</b>\n{head}\n"
        f"❓ {html.escape(q_text)}\n\n{opt_lines}\n\n"
        f"⏱ {PICK_TIME} second. Chupke se chuno!"
    )
    g.round_kb = Kb([[
        Btn(LETTERS[i], callback_data=f"p|{g.chat_id}|{g.round}|{i}") for i in range(n)
    ]])
    msg = await bot.send_message(g.chat_id, render_round(g), reply_markup=g.round_kb)
    g.round_msg_id = msg.message_id

    try:
        await asyncio.wait_for(g.done.wait(), PICK_TIME)
    except asyncio.TimeoutError:
        pass
    g.phase = "reveal"
    await safe_edit(bot, g.chat_id, g.round_msg_id, g.round_text + "\n\n🔒 <b>Time up!</b>")

    # --- result nikalo ---
    groups = {i: [u for u, p in g.picks.items() if p == i] for i in range(n)}
    nonempty = {i: l for i, l in groups.items() if l}
    missing = [u for u in alive if u not in g.picks]

    losing_opts = []
    if nonempty:
        sizes = [len(l) for l in nonempty.values()]
        big, small = max(sizes), min(sizes)
        if ulta:
            if len(nonempty) > 1 and big != small:
                losing_opts = [i for i, l in nonempty.items() if len(l) == small]
        else:
            if big >= 2 and (len(nonempty) == 1 or big != small):
                losing_opts = [i for i, l in nonempty.items() if len(l) == big]

    losers = set(missing)
    for i in losing_opts:
        losers.update(groups[i])

    new_shields = []
    if not ulta:
        for l in nonempty.values():
            u = l[0]
            if len(l) == 1 and u not in losers and u not in g.shields:
                g.shields.add(u)
                new_shields.append(u)

    blocked, hurt = [], []
    for u in losers:
        if u in g.shields:
            g.shields.discard(u)
            blocked.append(u)
        else:
            g.lives[u] -= 1
            hurt.append(u)

    revived = False
    if not g.alive():  # sab ek saath out ho gaye
        for u in hurt:
            g.lives[u] = 1
        revived = True

    # --- result message ---
    names = lambda us: ", ".join(g.name(u) for u in us)
    lines = [f"📊 <b>Round {g.round} ka result</b>\n"]
    for i in range(n):
        l = groups[i]
        mark = " ❌" if i in losing_opts else ""
        lines.append(f"<b>{LETTERS[i]}</b> ({len(l)} 👥){mark}: {names(l) if l else '—'}")
    if missing:
        lines.append(f"\n😴 Kuch nahi chuna: {names(missing)}")
    if not losing_opts:
        lines.append("\n🤝 Is baar koi option nahi haara!")
    if blocked:
        lines.append(f"🛡 Shield ne bachaya: {names(blocked)}")
    if new_shields:
        lines.append(f"🛡 Naya shield mila (akele the): {names(new_shields)}")
    out = [u for u in hurt if g.lives[u] == 0]
    if out:
        lines.append(f"💀 Out: {names(out)}")
    if revived:
        lines.append("😅 Sab ek saath out ho rahe the, isliye sabko 1 ❤️ wapas!")

    lines.append("\n<b>Scoreboard</b>")
    for u in sorted(g.alive(), key=lambda u: -g.lives[u]):
        lines.append(f"{g.status(u)}  {g.name(u)}")
    await bot.send_message(g.chat_id, "\n".join(lines))


async def announce_winner(bot, g):
    alive = g.alive()
    if len(alive) == 1:
        text = f"🏆 <b>Winner: {g.name(alive[0])}!</b>\nBheed se bach ke nikal gaya 🐑"
    else:
        best = max(g.lives[u] for u in alive)
        winners = [u for u in alive if g.lives[u] == best]
        text = (f"🏁 {MAX_ROUNDS} rounds khatam!\n"
                f"🏆 <b>Winner:</b> {', '.join(g.name(u) for u in winners)} ({best} ❤️)")
    await bot.send_message(g.chat_id, text + "\n\nNaya game: /newgame")


# ---------- handlers ----------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    log.info("/start mila from %s", update.effective_user.id if update.effective_user else "?")
    await update.message.reply_text(RULES + "\n\nMujhe group me add karo aur /newgame likho.")


async def cmd_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(RULES)


async def cmd_newgame(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat, user = update.effective_chat, update.effective_user
    if chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        await update.message.reply_text("Ye game group me khelte hain. Mujhe group me add karo.")
        return
    if chat.id in games:
        await update.message.reply_text("Is group me game pehle se chal raha hai. Band karne ke liye /cancel")
        return
    g = Game(chat.id, user.id)
    g.players[user.id] = user.first_name
    games[chat.id] = g
    msg = await update.message.reply_text(lobby_text(g), reply_markup=lobby_kb(chat.id))
    g.lobby_msg_id = msg.message_id
    g.task = context.application.create_task(lobby_timer(context.application, g))


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat, user = update.effective_chat, update.effective_user
    g = games.get(chat.id)
    if not g:
        await update.message.reply_text("Abhi koi game nahi chal raha.")
        return
    if user.id != g.host_id:
        member = await context.bot.get_chat_member(chat.id, user.id)
        if member.status not in ("administrator", "creator"):
            await update.message.reply_text("Sirf host ya group admin game cancel kar sakta hai.")
            return
    games.pop(chat.id, None)
    if g.task:
        g.task.cancel()
    await update.message.reply_text("🛑 Game cancel ho gaya.")


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    parts = q.data.split("|")
    kind, chat_id = parts[0], int(parts[1])
    g = games.get(chat_id)
    u = q.from_user
    if not g:
        await q.answer("Ye game khatam ho chuka hai.", show_alert=True)
        return

    # --- lobby buttons ---
    if kind in ("join", "leave", "start"):
        if g.phase != "lobby":
            await q.answer("Game shuru ho chuka hai.")
            return
        if kind == "join":
            if u.id in g.players:
                await q.answer("Tum already lobby me ho 👍")
                return
            if len(g.players) >= MAX_P:
                await q.answer("Lobby full hai.", show_alert=True)
                return
            g.players[u.id] = u.first_name
            await q.answer("Joined! 🐑")
        elif kind == "leave":
            if u.id not in g.players:
                await q.answer("Tum lobby me nahi ho.")
                return
            del g.players[u.id]
            await q.answer("Lobby chhod di.")
            if not g.players:
                games.pop(chat_id, None)
                if g.task:
                    g.task.cancel()
                await safe_edit(context.bot, chat_id, g.lobby_msg_id, "Lobby khali ho gayi. Dobara: /newgame")
                return
            if u.id == g.host_id:
                g.host_id = next(iter(g.players))
        else:  # start
            if u.id != g.host_id:
                await q.answer("Sirf host start kar sakta hai.", show_alert=True)
                return
            if len(g.players) < MIN_P:
                await q.answer(f"Kam se kam {MIN_P} players chahiye.", show_alert=True)
                return
            await q.answer("Shuru! 🚀")
            begin(context.application, g)
            return

        await safe_edit(context.bot, chat_id, g.lobby_msg_id, lobby_text(g), lobby_kb(chat_id))
        if len(g.players) == MAX_P:
            begin(context.application, g)
        return

    # --- round pick ---
    if kind == "p":
        rnd, opt = int(parts[2]), int(parts[3])
        if g.phase != "pick" or rnd != g.round:
            await q.answer("Ye round khatam ho gaya.")
            return
        if u.id not in g.alive_now:
            await q.answer("Tum is round me nahi khel rahe.", show_alert=True)
            return
        is_new = u.id not in g.picks
        g.picks[u.id] = opt
        await q.answer(f"✅ Tumne {LETTERS[opt]} chuna. Time khatam hone tak badal sakte ho.")
        if is_new:
            await safe_edit(context.bot, chat_id, g.round_msg_id, render_round(g), g.round_kb)
            if len(g.picks) == len(g.alive_now):
                g.done.set()


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.error("Error aaya:", exc_info=context.error)


async def post_init(app: Application):
    me = await app.bot.get_me()
    # Agar pehle webhook laga tha to hata do, warna polling ko updates nahi milte
    await app.bot.delete_webhook(drop_pending_updates=False)
    log.info("Bot online hai: @%s (id %s)", me.username, me.id)


def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN environment variable set karo.")
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .defaults(Defaults(parse_mode=ParseMode.HTML))
        .post_init(post_init)
        .build()
    )
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler(["rules", "help"], cmd_rules))
    app.add_handler(CommandHandler("newgame", cmd_newgame))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_error_handler(on_error)
    print("Bheed Se Bach bot chal raha hai...", flush=True)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
