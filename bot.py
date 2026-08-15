import asyncio
import sqlite3
import datetime
import random
import string
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# ===== КОНФИГ =====
BOT_TOKEN = "8983121048:AAFaT30t0AkZpzqGUbG5BEZd_5URAlN2d8k"
OWNER_ID = 5249255370
BOT_USERNAME = "ClickGoldbot"
CHANNEL_USERNAME = "@ClickGoldSo2"

MAX_BASE_CLICKS = 100
MAX_EXTRA_LIMIT = 300
REF_BONUS_GOLD = 0.5
REF_BONUS_LIMIT = 5
MAX_REF_BONUS_LIMIT = 100
DAILY_MIN_BONUS = 0.5
AD_VIEW_LIMIT = 10
AD_REWARD_MIN = 0.2
AD_REWARD_MAX = 0.5
GOLD_PRICE_PER_UNIT = 0.3

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ===== БАЗА ДАННЫХ =====
def init_db():
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            gold REAL DEFAULT 0,
            last_click_time TEXT,
            clicks_today INTEGER DEFAULT 0,
            total_clicks INTEGER DEFAULT 0,
            email TEXT,
            password TEXT,
            account_id TEXT,
            avatar_file_id TEXT,
            registered BOOLEAN DEFAULT 0,
            referrer_id INTEGER,
            ref_code TEXT,
            extra_limit INTEGER DEFAULT 0,
            ref_limit_bonus INTEGER DEFAULT 0,
            activated_referral BOOLEAN DEFAULT 0,
            level INTEGER DEFAULT 1,
            daily_streak INTEGER DEFAULT 0,
            last_daily_claim TEXT,
            total_gold_earned REAL DEFAULT 0,
            ad_views_today INTEGER DEFAULT 0,
            last_ad_view_date TEXT,
            gold_multiplier_end TEXT,
            temp_extra_limit INTEGER DEFAULT 0,
            temp_extra_end TEXT,
            banned BOOLEAN DEFAULT 0,
            daily_clicks INTEGER DEFAULT 0,
            daily_gold REAL DEFAULT 0,
            stat_date TEXT,
            username TEXT,
            secret_code TEXT
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS referrals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            referrer_id INTEGER,
            referred_id INTEGER,
            activated BOOLEAN DEFAULT 0
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS ads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            text TEXT,
            photo_file_id TEXT,
            price INTEGER,
            views_limit INTEGER,
            views_used INTEGER DEFAULT 0,
            active BOOLEAN DEFAULT 1,
            created_at TEXT
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS ad_views (
            user_id INTEGER,
            ad_id INTEGER,
            viewed_at TEXT,
            PRIMARY KEY (user_id, ad_id)
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS promocodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE,
            type TEXT,
            value REAL,
            duration_minutes INTEGER,
            uses_limit INTEGER,
            used_count INTEGER DEFAULT 0,
            created_at TEXT,
            created_by INTEGER
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS promocode_uses (
            user_id INTEGER,
            code_id INTEGER,
            PRIMARY KEY (user_id, code_id)
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS withdrawals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount REAL,
            status TEXT DEFAULT 'pending',
            created_at TEXT
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount REAL,
            status TEXT DEFAULT 'pending',
            created_at TEXT,
            photo_file_id TEXT
        )
    ''')
    cur.execute("PRAGMA table_info(users)")
    columns = [col[1] for col in cur.fetchall()]
    if "banned" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN banned BOOLEAN DEFAULT 0")
    if "daily_clicks" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN daily_clicks INTEGER DEFAULT 0")
    if "daily_gold" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN daily_gold REAL DEFAULT 0")
    if "stat_date" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN stat_date TEXT")
    if "username" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN username TEXT")
    if "secret_code" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN secret_code TEXT")
    conn.commit()
    conn.close()

init_db()

# ===== ФУНКЦИИ =====
def generate_secret_code():
    while True:
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('SELECT 1 FROM users WHERE secret_code = ?', (code,))
        if not cur.fetchone():
            conn.close()
            return code
        conn.close()

def get_user(user_id):
    conn = sqlite3.connect('goldfarm.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cur.fetchone()
    conn.close()
    return user

def create_user(user_id, referrer_id=None):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    ref_code = str(user_id)
    secret = generate_secret_code()
    now = datetime.datetime.now().isoformat()
    cur.execute('''
        INSERT INTO users (user_id, last_click_time, ref_code, referrer_id, extra_limit, ref_limit_bonus, activated_referral, banned, stat_date, username, secret_code)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, now, ref_code, referrer_id, 0, 0, 0, 0, now, None, secret))
    conn.commit()
    conn.close()
    return secret

def update_username(user_id, username):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('UPDATE users SET username = ? WHERE user_id = ?', (username, user_id))
    conn.commit()
    conn.close()

def update_gold(user_id, amount):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('UPDATE users SET gold = gold + ?, total_gold_earned = total_gold_earned + ? WHERE user_id = ?',
                (amount, amount, user_id))
    conn.commit()
    conn.close()

def add_withdrawal(user_id, amount):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('INSERT INTO withdrawals (user_id, amount, created_at) VALUES (?, ?, ?)',
                (user_id, amount, datetime.datetime.now().isoformat()))
    conn.commit()
    conn.close()

def get_total_withdrawals():
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT COUNT(*) FROM withdrawals')
    count = cur.fetchone()[0]
    cur.execute('SELECT SUM(amount) FROM withdrawals')
    total = cur.fetchone()[0] or 0
    conn.close()
    return count, total

def get_user_withdrawal_count(user_id):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT COUNT(*) FROM withdrawals WHERE user_id = ?', (user_id,))
    count = cur.fetchone()[0]
    conn.close()
    return count

def get_clicks_today(user_id):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT clicks_today, last_click_time FROM users WHERE user_id = ?', (user_id,))
    res = cur.fetchone()
    conn.close()
    if res:
        clicks, last_time = res
        last_time = datetime.datetime.fromisoformat(last_time)
        now = datetime.datetime.now()
        if now - last_time > datetime.timedelta(hours=1):
            conn = sqlite3.connect('goldfarm.db')
            cur = conn.cursor()
            cur.execute('UPDATE users SET clicks_today = 0, last_click_time = ? WHERE user_id = ?',
                        (now.isoformat(), user_id))
            conn.commit()
            conn.close()
            return 0
        return clicks
    return 0

def increment_clicks(user_id):
    now = datetime.datetime.now()
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('UPDATE users SET clicks_today = clicks_today + 1, total_clicks = total_clicks + 1, last_click_time = ? WHERE user_id = ?',
                (now.isoformat(), user_id))
    user = get_user(user_id)
    if user:
        stat_date = user['stat_date']
        today = now.date().isoformat()
        if stat_date != today:
            cur.execute('UPDATE users SET daily_clicks = 0, daily_gold = 0, stat_date = ? WHERE user_id = ?',
                        (today, user_id))
    cur.execute('UPDATE users SET daily_clicks = daily_clicks + 1 WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def increment_daily_gold(user_id, amount):
    now = datetime.datetime.now()
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    user = get_user(user_id)
    if user:
        stat_date = user['stat_date']
        today = now.date().isoformat()
        if stat_date != today:
            cur.execute('UPDATE users SET daily_clicks = 0, daily_gold = 0, stat_date = ? WHERE user_id = ?',
                        (today, user_id))
    cur.execute('UPDATE users SET daily_gold = daily_gold + ? WHERE user_id = ?', (amount, user_id))
    conn.commit()
    conn.close()

def get_level(user_id):
    user = get_user(user_id)
    if user:
        total_clicks = user['total_clicks'] or 0
        return total_clicks // 50 + 1
    return 1

def get_level_bonus_limit(level):
    return max(0, level - 1)

def get_extra_limit(user_id):
    user = get_user(user_id)
    if user:
        extra = user['extra_limit'] or 0
        ref_bonus = user['ref_limit_bonus'] or 0
        level_bonus = get_level_bonus_limit(get_level(user_id))
        temp_extra = user['temp_extra_limit'] or 0
        temp_end = user['temp_extra_end']
        if temp_end:
            try:
                end = datetime.datetime.fromisoformat(temp_end)
                if datetime.datetime.now() > end:
                    temp_extra = 0
                    conn = sqlite3.connect('goldfarm.db')
                    cur = conn.cursor()
                    cur.execute('UPDATE users SET temp_extra_limit = 0, temp_extra_end = NULL WHERE user_id = ?', (user_id,))
                    conn.commit()
                    conn.close()
            except:
                pass
        return extra + ref_bonus + level_bonus + temp_extra
    return 0

def get_max_clicks(user_id):
    return MAX_BASE_CLICKS + get_extra_limit(user_id)

def get_gold_multiplier(user_id):
    user = get_user(user_id)
    if user:
        end_str = user['gold_multiplier_end']
        if end_str:
            try:
                end = datetime.datetime.fromisoformat(end_str)
                if datetime.datetime.now() <= end:
                    return 2
                else:
                    conn = sqlite3.connect('goldfarm.db')
                    cur = conn.cursor()
                    cur.execute('UPDATE users SET gold_multiplier_end = NULL WHERE user_id = ?', (user_id,))
                    conn.commit()
                    conn.close()
            except:
                pass
    return 1

def activate_referral(referred_id):
    user = get_user(referred_id)
    if not user or user['activated_referral'] == 1:
        return
    referrer_id = user['referrer_id']
    if referrer_id:
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('SELECT activated FROM referrals WHERE referred_id = ?', (referred_id,))
        res = cur.fetchone()
        if res and res[0] == 1:
            conn.close()
            return
        update_gold(referrer_id, REF_BONUS_GOLD)
        cur.execute('UPDATE users SET ref_limit_bonus = ref_limit_bonus + ? WHERE user_id = ?',
                    (REF_BONUS_LIMIT, referrer_id))
        cur.execute('UPDATE users SET activated_referral = 1 WHERE user_id = ?', (referred_id,))
        cur.execute('UPDATE referrals SET activated = 1 WHERE referred_id = ?', (referred_id,))
        conn.commit()
        conn.close()
        asyncio.create_task(bot.send_message(referrer_id,
            f"🎉 Ваш реферал @{referred_id} активировался! Вы получили +{REF_BONUS_GOLD} голды и +{REF_BONUS_LIMIT} к лимиту."))
    else:
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET activated_referral = 1 WHERE user_id = ?', (referred_id,))
        conn.commit()
        conn.close()

def get_referral_count(referrer_id):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT COUNT(*) FROM referrals WHERE referrer_id = ? AND activated = 1', (referrer_id,))
    count = cur.fetchone()[0]
    conn.close()
    return count

def add_referral(referrer_id, referred_id):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('INSERT INTO referrals (referrer_id, referred_id) VALUES (?, ?)', (referrer_id, referred_id))
    conn.commit()
    conn.close()

def get_active_ad():
    conn = sqlite3.connect('goldfarm.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute('SELECT * FROM ads WHERE active = 1 AND views_used < views_limit ORDER BY random() LIMIT 1')
    ad = cur.fetchone()
    conn.close()
    return ad

def user_can_view_ad(user_id):
    user = get_user(user_id)
    if not user:
        return False
    now = datetime.datetime.now().date()
    last_date = user['last_ad_view_date']
    if last_date:
        last_date = datetime.datetime.fromisoformat(last_date).date()
        if last_date == now:
            return user['ad_views_today'] < AD_VIEW_LIMIT
        else:
            conn = sqlite3.connect('goldfarm.db')
            cur = conn.cursor()
            cur.execute('UPDATE users SET ad_views_today = 0, last_ad_view_date = ? WHERE user_id = ?',
                        (datetime.datetime.now().isoformat(), user_id))
            conn.commit()
            conn.close()
            return True
    else:
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET last_ad_view_date = ? WHERE user_id = ?',
                    (datetime.datetime.now().isoformat(), user_id))
        conn.commit()
        conn.close()
        return True

def increment_ad_view(user_id, ad_id):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('UPDATE users SET ad_views_today = ad_views_today + 1 WHERE user_id = ?', (user_id,))
    cur.execute('UPDATE ads SET views_used = views_used + 1 WHERE id = ?', (ad_id,))
    cur.execute('INSERT OR IGNORE INTO ad_views (user_id, ad_id, viewed_at) VALUES (?, ?, ?)',
                (user_id, ad_id, datetime.datetime.now().isoformat()))
    conn.commit()
    conn.close()

def has_user_viewed_ad(user_id, ad_id):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT 1 FROM ad_views WHERE user_id = ? AND ad_id = ?', (user_id, ad_id))
    res = cur.fetchone()
    conn.close()
    return res is not None

def generate_promo_code():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

def create_promo_code(code, type, value, duration_minutes, uses_limit, created_by):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('''
        INSERT INTO promocodes (code, type, value, duration_minutes, uses_limit, created_at, created_by)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (code, type, value, duration_minutes, uses_limit, datetime.datetime.now().isoformat(), created_by))
    conn.commit()
    conn.close()

def get_promo_code(code):
    conn = sqlite3.connect('goldfarm.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute('SELECT * FROM promocodes WHERE code = ?', (code,))
    promo = cur.fetchone()
    conn.close()
    return promo

def use_promo_code(user_id, code_id):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('UPDATE promocodes SET used_count = used_count + 1 WHERE id = ?', (code_id,))
    cur.execute('INSERT INTO promocode_uses (user_id, code_id) VALUES (?, ?)', (user_id, code_id))
    conn.commit()
    conn.close()

def has_user_used_promo(user_id, code_id):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT 1 FROM promocode_uses WHERE user_id = ? AND code_id = ?', (user_id, code_id))
    res = cur.fetchone()
    conn.close()
    return res is not None

def get_total_users():
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT COUNT(*) FROM users')
    count = cur.fetchone()[0]
    conn.close()
    return count

def get_total_clicks():
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT SUM(total_clicks) FROM users')
    total = cur.fetchone()[0] or 0
    conn.close()
    return total

def get_total_gold():
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT SUM(gold) FROM users')
    total = cur.fetchone()[0] or 0
    conn.close()
    return total

def get_top_clicks(limit=5):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT user_id, username, total_clicks FROM users ORDER BY total_clicks DESC LIMIT ?', (limit,))
    rows = cur.fetchall()
    conn.close()
    return rows

def get_top_gold(limit=5):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT user_id, username, gold FROM users ORDER BY gold DESC LIMIT ?', (limit,))
    rows = cur.fetchall()
    conn.close()
    return rows

def get_top_daily_clicks(limit=5):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT user_id, username, daily_clicks FROM users WHERE stat_date = ? ORDER BY daily_clicks DESC LIMIT ?',
                (datetime.datetime.now().date().isoformat(), limit))
    rows = cur.fetchall()
    conn.close()
    return rows

def get_top_daily_gold(limit=5):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('SELECT user_id, username, daily_gold FROM users WHERE stat_date = ? ORDER BY daily_gold DESC LIMIT ?',
                (datetime.datetime.now().date().isoformat(), limit))
    rows = cur.fetchall()
    conn.close()
    return rows

def is_banned(user_id):
    user = get_user(user_id)
    return user and user['banned'] == 1

def resolve_user(identifier):
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    if identifier.isdigit():
        user_id = int(identifier)
        cur.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,))
    else:
        cur.execute('SELECT user_id FROM users WHERE secret_code = ?', (identifier,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None

# ===== ПРОВЕРКА ПОДПИСКИ =====
async def check_subscription(user_id):
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        return member.status in ("member", "administrator", "creator")
    except:
        return False

async def require_subscription(message_or_callback, user_id):
    if not await check_subscription(user_id):
        text = ("📣 Для использования бота подпишитесь на наш канал:\n"
                "👉 " + CHANNEL_USERNAME + "\n\n"
                "После подписки нажмите кнопку ниже.")
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_sub")],
            [InlineKeyboardButton(text="📣 Перейти в канал", url="https://t.me/" + CHANNEL_USERNAME.replace("@",""))]
        ])
        if isinstance(message_or_callback, types.Message):
            await message_or_callback.answer(text, reply_markup=kb)
        else:
            await message_or_callback.message.edit_text(text, reply_markup=kb)
            await message_or_callback.answer()
        return False
    return True

# ===== КЛАВИАТУРЫ =====
def main_menu():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=" 🪙 Тапать 🪙 ", callback_data="tap")],
        [InlineKeyboardButton(text=" 📊 Профиль 📊 ", callback_data="profile")],
        [InlineKeyboardButton(text=" 🔗 Рефералы 🔗 ", callback_data="ref")],
        [InlineKeyboardButton(text=" 🎁 Ежедневный бонус 🎁 ", callback_data="daily")],
        [InlineKeyboardButton(text=" 🔼 Увеличить лимит 🔼 ", callback_data="upgrade")],
        [InlineKeyboardButton(text=" 📢 Реклама 📢 ", callback_data="ad_menu")],
        [InlineKeyboardButton(text=" 🎫 Промокоды 🎫 ", callback_data="promo_menu")],
        [InlineKeyboardButton(text=" 📈 Статистика 📈 ", callback_data="stats")],
        [InlineKeyboardButton(text=" 🎰 Казино 🎰 ", callback_data="casino")],
        [InlineKeyboardButton(text=" 📣 Наш канал ", url="https://t.me/ClickGoldSo2")],
        [InlineKeyboardButton(text=" 💰 Купить голду ", callback_data="buy_gold")],
        [InlineKeyboardButton(text=" 💻 Купить читы ", callback_data="buy_cheats")],
        [InlineKeyboardButton(text=" 🛠 Техподдержка 🛠 ", callback_data="support")],
        [InlineKeyboardButton(text=" 💸 Вывод 💸 ", callback_data="withdraw")]
    ])
    return kb

def promo_menu_keyboard():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Ввести код", callback_data="enter_promo")],
        [InlineKeyboardButton(text="🆕 Создать код", callback_data="create_promo")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]
    ])
    return kb

def ad_menu_keyboard():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👁️ Смотреть рекламу", callback_data="watch_ad")],
        [InlineKeyboardButton(text="📢 Рекламировать сервис", callback_data="promote_service")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]
    ])
    return kb

def service_choice():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌐 Google аккаунт", callback_data="reg_google")],
        [InlineKeyboardButton(text="🔵 ВКонтакте", callback_data="reg_vk")]
    ])
    return kb

def ad_view_keyboard(ad_id):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 Получить награду", callback_data=f"ad_reward_{ad_id}")]
    ])
    return kb

# ===== СОСТОЯНИЯ =====
class RegisterStates(StatesGroup):
    waiting_email = State()
    waiting_password = State()
    waiting_account_id = State()
    waiting_avatar = State()
    waiting_amount = State()

class AddAdStates(StatesGroup):
    waiting_text = State()
    waiting_photo = State()
    waiting_views = State()
    waiting_confirm = State()

class MailStates(StatesGroup):
    waiting_text = State()
    waiting_confirm = State()

class PromoStates(StatesGroup):
    waiting_code = State()
    waiting_code_text = State()
    waiting_type = State()
    waiting_value = State()
    waiting_duration = State()
    waiting_uses = State()
    waiting_confirm = State()

class BuyGoldStates(StatesGroup):
    waiting_amount = State()
    waiting_photo = State()

class CasinoStates(StatesGroup):
    waiting_bet = State()
    choosing_multiplier = State()
    choosing_side = State()
    choosing_number = State()

# ===== КОМАНДА /help =====
@dp.message(Command("help"))
async def help_command(message: types.Message):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    if user_id == OWNER_ID:
        text = ("👑 **Команды администратора:**\n"
                "/help - показать это сообщение\n"
                "/mail - сделать рассылку\n"
                "/add - добавить рекламное объявление\n"
                "/givegold <сумма> [user_id или secret_code] - выдать голду\n"
                "/takegold <сумма> [user_id или secret_code] - забрать голду\n"
                "/info [user_id или secret_code] - информация о пользователе\n"
                "/ban [user_id или secret_code] - забанить\n"
                "/unban [user_id или secret_code] - разбанить\n\n"
                "📌 Вместо user_id можно использовать секретный код из профиля.")
    else:
        text = ("📖 **Доступные команды:**\n"
                "/start - запустить бота\n"
                "/help - показать это сообщение\n"
                "/stats - общая статистика (есть кнопка в меню)\n\n"
                "Все основные функции доступны через кнопки в меню.\n"
                "По вопросам обращайтесь в техподдержку: @ClickGold_Help")
    await message.answer(text, reply_markup=main_menu())

# ===== АДМИН-КОМАНДЫ =====
@dp.message(Command("mail"))
async def mail_start(message: types.Message, state: FSMContext):
    if message.from_user.id != OWNER_ID:
        await message.answer("❌ Нет прав.")
        return
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    await state.clear()
    await message.answer("✏️ Введите текст сообщения для рассылки:")
    await state.set_state(MailStates.waiting_text)

@dp.message(MailStates.waiting_text)
async def mail_text(message: types.Message, state: FSMContext):
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    await state.update_data(mail_text=message.text)
    await message.answer(f"📢 Текст рассылки:\n\n{message.text}\n\nПодтвердите отправку (да / нет):")
    await state.set_state(MailStates.waiting_confirm)

@dp.message(MailStates.waiting_confirm)
async def mail_confirm(message: types.Message, state: FSMContext):
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    if message.text.lower() in ("да", "yes", "y"):
        data = await state.get_data()
        text = data['mail_text']
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('SELECT user_id FROM users WHERE banned = 0')
        users = cur.fetchall()
        conn.close()
        count = 0
        for row in users:
            try:
                await bot.send_message(row[0], text)
                count += 1
                await asyncio.sleep(0.05)
            except:
                pass
        await message.answer(f"✅ Рассылка завершена. Отправлено {count} пользователям.")
    else:
        await message.answer("❌ Рассылка отменена.")
    await state.clear()

@dp.message(Command("add"))
async def add_ad_start(message: types.Message, state: FSMContext):
    if message.from_user.id != OWNER_ID:
        await message.answer("❌ Нет прав.")
        return
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    await state.clear()
    await message.answer("✏️ Введите текст рекламного объявления (до 500 символов):")
    await state.set_state(AddAdStates.waiting_text)

@dp.message(AddAdStates.waiting_text)
async def add_ad_text(message: types.Message, state: FSMContext):
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    if len(message.text) > 500:
        await message.answer("❌ Слишком длинный текст. Максимум 500 символов.")
        return
    await state.update_data(ad_text=message.text)
    await message.answer("📸 Отправьте фото (или /skip, чтобы пропустить):")
    await state.set_state(AddAdStates.waiting_photo)

@dp.message(AddAdStates.waiting_photo, F.photo)
async def add_ad_photo(message: types.Message, state: FSMContext):
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    file_id = message.photo[-1].file_id
    await state.update_data(ad_photo=file_id)
    await message.answer("✅ Фото получено. Введите количество показов (например, 100):")
    await state.set_state(AddAdStates.waiting_views)

@dp.message(AddAdStates.waiting_photo, Command("skip"))
async def add_ad_skip_photo(message: types.Message, state: FSMContext):
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    await state.update_data(ad_photo=None)
    await message.answer("⏭️ Фото пропущено. Введите количество показов (например, 100):")
    await state.set_state(AddAdStates.waiting_views)

@dp.message(AddAdStates.waiting_views)
async def add_ad_views(message: types.Message, state: FSMContext):
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    try:
        views = int(message.text)
        if views <= 0:
            await message.answer("❌ Количество показов должно быть положительным.")
            return
        await state.update_data(ad_views=views)
        data = await state.get_data()
        text = data['ad_text']
        photo = data.get('ad_photo')
        confirm_text = f"📢 Объявление:\n\n{text}\n"
        if photo:
            confirm_text += "📸 С фото\n"
        confirm_text += f"\n📊 Показов: {views}\n💰 Стоимость: {(views // 100 + (1 if views % 100 else 0)) * 50} голды (50 за 100 показов).\n\nПодтвердите (да / нет):"
        await message.answer(confirm_text)
        await state.set_state(AddAdStates.waiting_confirm)
    except ValueError:
        await message.answer("❌ Введите целое число.")

@dp.message(AddAdStates.waiting_confirm)
async def add_ad_confirm(message: types.Message, state: FSMContext):
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    if message.text.lower() in ("да", "yes", "y"):
        data = await state.get_data()
        text = data['ad_text']
        photo = data.get('ad_photo')
        views = data['ad_views']
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO ads (user_id, text, photo_file_id, price, views_limit, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (OWNER_ID, text, photo, 50, views, datetime.datetime.now().isoformat()))
        conn.commit()
        conn.close()
        await message.answer("✅ Реклама добавлена и активна!")
    else:
        await message.answer("❌ Отменено.")
    await state.clear()

@dp.message(Command("givegold"))
async def give_gold(message: types.Message, state: FSMContext):
    await state.clear()
    if message.from_user.id != OWNER_ID:
        await message.answer("❌ Нет прав.")
        return
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Использование: /givegold <сумма> [user_id или secret_code]")
        return
    try:
        amount = float(args[1])
        if len(args) > 2:
            identifier = args[2]
            target_id = resolve_user(identifier)
            if target_id is None:
                await message.answer("❌ Пользователь не найден.")
                return
        else:
            target_id = message.from_user.id
        update_gold(target_id, amount)
        increment_daily_gold(target_id, amount)
        await message.answer(f"✅ Начислено {amount} голды. Новый баланс: {get_user(target_id)['gold']:.2f}")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

@dp.message(Command("takegold"))
async def take_gold(message: types.Message, state: FSMContext):
    await state.clear()
    if message.from_user.id != OWNER_ID:
        await message.answer("❌ Нет прав.")
        return
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Использование: /takegold <сумма> [user_id или secret_code]")
        return
    try:
        amount = float(args[1])
        if len(args) > 2:
            identifier = args[2]
            target_id = resolve_user(identifier)
            if target_id is None:
                await message.answer("❌ Пользователь не найден.")
                return
        else:
            target_id = message.from_user.id
        user = get_user(target_id)
        if not user or user['gold'] < amount:
            await message.answer(f"❌ У пользователя {user['gold']:.2f} голды, а вы пытаетесь снять {amount}.")
            return
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET gold = gold - ? WHERE user_id = ?', (amount, target_id))
        conn.commit()
        conn.close()
        await message.answer(f"✅ Снято {amount} голды. Новый баланс: {get_user(target_id)['gold']:.2f}")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

@dp.message(Command("info"))
async def info_user(message: types.Message):
    if message.from_user.id != OWNER_ID:
        await message.answer("❌ Нет прав.")
        return
    if is_banned(message.from_user.id):
        await message.answer("⛔ Вы забанены.")
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Использование: /info [user_id или secret_code]")
        return
    try:
        identifier = args[1]
        target_id = resolve_user(identifier)
        if target_id is None:
            await message.answer("❌ Пользователь не найден.")
            return
        user = get_user(target_id)
        if not user:
            await message.answer("❌ Пользователь не найден.")
            return
        info = (f"📊 Информация о пользователе {target_id}:\n"
                f"👤 Username: @{user['username'] if user['username'] else 'нет'}\n"
                f"🔑 Секретный код: {user['secret_code']}\n"
                f"💰 Голда: {user['gold']:.2f}\n"
                f"🖱 Кликов всего: {user['total_clicks']}\n"
                f"🎚️ Уровень: {get_level(target_id)}\n"
                f"📈 Доп. лимит: {get_extra_limit(target_id)}\n"
                f"👥 Рефералов: {get_referral_count(target_id)}\n"
                f"⛔ Забанен: {'Да' if user['banned'] else 'Нет'}\n"
                f"📅 Дата регистрации: {user['last_click_time'][:10] if user['last_click_time'] else 'неизв.'}\n"
                f"📤 Выводов: {get_user_withdrawal_count(target_id)}\n"
                f"⚡ Множитель: {get_gold_multiplier(target_id)}x")
        await message.answer(info)
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

@dp.message(Command("ban"))
async def ban_user(message: types.Message):
    if message.from_user.id != OWNER_ID:
        await message.answer("❌ Нет прав.")
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Использование: /ban [user_id или secret_code]")
        return
    try:
        identifier = args[1]
        target_id = resolve_user(identifier)
        if target_id is None:
            await message.answer("❌ Пользователь не найден.")
            return
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET banned = 1 WHERE user_id = ?', (target_id,))
        conn.commit()
        conn.close()
        await message.answer(f"✅ Пользователь {target_id} забанен.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

@dp.message(Command("unban"))
async def unban_user(message: types.Message):
    if message.from_user.id != OWNER_ID:
        await message.answer("❌ Нет прав.")
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Использование: /unban [user_id или secret_code]")
        return
    try:
        identifier = args[1]
        target_id = resolve_user(identifier)
        if target_id is None:
            await message.answer("❌ Пользователь не найден.")
            return
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET banned = 0 WHERE user_id = ?', (target_id,))
        conn.commit()
        conn.close()
        await message.answer(f"✅ Пользователь {target_id} разбанен.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

# ===== ОБРАБОТЧИКИ КНОПОК =====
@dp.message(Command("start"))
async def start(message: types.Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены. Обратитесь в техподдержку.")
        return
    username = message.from_user.username
    if username:
        update_username(user_id, username)
    args = message.text.split()
    referrer_id = None
    if len(args) > 1:
        ref_code = args[1]
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('SELECT user_id FROM users WHERE ref_code = ?', (ref_code,))
        res = cur.fetchone()
        conn.close()
        if res and res[0] != user_id:
            referrer_id = res[0]
    user = get_user(user_id)
    if not user:
        secret = create_user(user_id, referrer_id)
        if referrer_id:
            add_referral(referrer_id, user_id)
            await message.answer("✅ Вы зарегистрированы по реферальной ссылке!")
        else:
            await message.answer("Добро пожаловать в ClickGold!")
        user = get_user(user_id)
    else:
        await message.answer("С возвращением!")
    secret = user['secret_code']
    await message.answer(
        f"Нажмите  🪙 Тапать 🪙  для заработка голды.\n"
        f"Ваш секретный код: `{secret}` (сохраните его)\n"
        f"Реферальная ссылка: https://t.me/{BOT_USERNAME}?start={user['ref_code']}",
        reply_markup=main_menu()
    )

@dp.callback_query(lambda c: c.data == "check_sub")
async def check_sub_callback(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if await check_subscription(user_id):
        await callback.message.edit_text("✅ Подписка подтверждена! Теперь вы можете пользоваться ботом.", reply_markup=main_menu())
    else:
        await callback.answer("❌ Вы ещё не подписались. Подпишитесь и нажмите снова.", show_alert=True)

@dp.callback_query(lambda c: c.data == "tap")
async def tap_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    user = get_user(user_id)
    if not user:
        await callback.answer("Сначала /start")
        return
    if user['activated_referral'] == 0:
        activate_referral(user_id)
    clicks_today = get_clicks_today(user_id)
    max_clicks = get_max_clicks(user_id)
    if clicks_today >= max_clicks:
        await callback.answer(f"Лимит ({max_clicks}) исчерпан. Попробуйте через час.", show_alert=True)
        return
    old_level = get_level(user_id)
    reward = round(random.uniform(0.05, 0.2), 2)
    multiplier = get_gold_multiplier(user_id)
    if multiplier > 1:
        reward = round(reward * multiplier, 2)
    update_gold(user_id, reward)
    increment_clicks(user_id)
    increment_daily_gold(user_id, reward)
    new_level = get_level(user_id)
    new_gold = get_user(user_id)['gold']
    await callback.answer(f"+{reward} голды!")
    if new_level > old_level:
        await callback.message.answer(
            f"🎉 Поздравляем! Вы достигли {new_level} уровня!\n"
            f"Ваш лимит увеличен на +1 (теперь {get_max_clicks(user_id)} кликов в час)."
        )
    await callback.message.edit_text(
        f"[+] +{reward} голды\nВсего: {new_gold:.2f}\nКликов за час: {clicks_today+1}/{max_clicks}",
        reply_markup=main_menu()
    )

@dp.callback_query(lambda c: c.data == "profile")
async def profile_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    user = get_user(user_id)
    if not user:
        await callback.answer("Ошибка")
        return
    gold = user['gold']
    total_clicks = user['total_clicks']
    clicks_today = get_clicks_today(user_id)
    max_clicks = get_max_clicks(user_id)
    extra = get_extra_limit(user_id)
    ref_count = get_referral_count(user_id)
    level = get_level(user_id)
    ad_views = user['ad_views_today'] or 0
    multiplier = get_gold_multiplier(user_id)
    multiplier_text = f"x{multiplier}" if multiplier > 1 else "нет"
    withdrawal_count = get_user_withdrawal_count(user_id)
    secret = user['secret_code']
    await callback.message.edit_text(
        f"[ 📊 Профиль 📊 ]\n"
        f"💰 Голда: {gold:.2f}\n"
        f"🖱 Всего кликов: {total_clicks}\n"
        f"⏳ За час: {clicks_today}/{max_clicks}\n"
        f"📈 Доп. лимит: +{extra}\n"
        f"👥 Рефералов: {ref_count}\n"
        f"🎚️ Уровень: {level}\n"
        f"📺 Реклама сегодня: {ad_views}/{AD_VIEW_LIMIT}\n"
        f"⚡ Множитель голды: {multiplier_text}\n"
        f"📤 Выводов: {withdrawal_count}\n"
        f"🔑 Секретный код: `{secret}`",
        reply_markup=main_menu()
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "stats")
async def stats_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    total_users = get_total_users()
    total_clicks = get_total_clicks()
    total_gold = get_total_gold()
    withdrawal_count, withdrawal_sum = get_total_withdrawals()
    stats_text = (f"📊 **Общая статистика**\n\n"
                  f"👥 Всего пользователей: {total_users}\n"
                  f"🖱 Всего кликов: {total_clicks}\n"
                  f"💰 Всего голды в системе: {total_gold:.2f}\n"
                  f"📤 Всего выводов: {withdrawal_count}\n"
                  f"💳 Сумма выводов: {withdrawal_sum:.2f}\n\n")
    top_clicks = get_top_clicks(5)
    stats_text += "🏆 **Топ по кликам (всегда)**\n"
    if top_clicks:
        for i, (uid, username, clicks) in enumerate(top_clicks, 1):
            name = f"@{username}" if username else f"ID {uid}"
            stats_text += f"{i}. {name}: {clicks} кликов\n"
    else:
        stats_text += "Нет данных\n"
    stats_text += "\n"
    top_gold = get_top_gold(5)
    stats_text += "💰 **Топ по голде (всегда)**\n"
    if top_gold:
        for i, (uid, username, gold) in enumerate(top_gold, 1):
            name = f"@{username}" if username else f"ID {uid}"
            stats_text += f"{i}. {name}: {gold:.2f} голды\n"
    else:
        stats_text += "Нет данных\n"
    stats_text += "\n"
    top_daily_clicks = get_top_daily_clicks(5)
    stats_text += "📅 **Топ по кликам сегодня**\n"
    if top_daily_clicks:
        for i, (uid, username, clicks) in enumerate(top_daily_clicks, 1):
            name = f"@{username}" if username else f"ID {uid}"
            stats_text += f"{i}. {name}: {clicks} кликов\n"
    else:
        stats_text += "Нет данных\n"
    stats_text += "\n"
    top_daily_gold = get_top_daily_gold(5)
    stats_text += "📅 **Топ по голде сегодня**\n"
    if top_daily_gold:
        for i, (uid, username, gold) in enumerate(top_daily_gold, 1):
            name = f"@{username}" if username else f"ID {uid}"
            stats_text += f"{i}. {name}: {gold:.2f} голды\n"
    else:
        stats_text += "Нет данных\n"
    await callback.message.edit_text(stats_text, reply_markup=main_menu())
    await callback.answer()

@dp.callback_query(lambda c: c.data == "ref")
async def ref_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    user = get_user(user_id)
    if not user:
        await callback.answer("Сначала /start")
        return
    ref_code = user['ref_code'] or str(user_id)
    ref_count = get_referral_count(user_id)
    link = f"https://t.me/{BOT_USERNAME}?start={ref_code}"
    await callback.message.edit_text(
        f"[ 🔗 Рефералы 🔗 ]\n\n"
        f"Ваш код: `{ref_code}`\n"
        f"Ваша ссылка: {link}\n"
        f"Приглашено активированных: {ref_count}\n"
        f"За каждого активированного реферала вы получаете +{REF_BONUS_GOLD} голды и +{REF_BONUS_LIMIT} к лимиту.\n"
        f"(макс. бонус к лимиту от рефералов: {MAX_REF_BONUS_LIMIT})",
        reply_markup=main_menu()
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "daily")
async def daily_bonus(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    user = get_user(user_id)
    if not user:
        await callback.answer("Сначала /start")
        return
    now = datetime.datetime.now()
    last_claim_str = user['last_daily_claim']
    streak = user['daily_streak'] or 0
    if last_claim_str:
        last_claim = datetime.datetime.fromisoformat(last_claim_str)
        delta = now - last_claim
        if delta.total_seconds() < 86400:
            await callback.answer("Вы уже получили сегодняшний бонус! Завтра будет больше.", show_alert=True)
            return
        elif delta.total_seconds() > 172800:
            streak = 0
    bonus = DAILY_MIN_BONUS * (streak + 1)
    update_gold(user_id, bonus)
    increment_daily_gold(user_id, bonus)
    new_streak = streak + 1
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('UPDATE users SET daily_streak = ?, last_daily_claim = ? WHERE user_id = ?',
                (new_streak, now.isoformat(), user_id))
    conn.commit()
    conn.close()
    await callback.answer(f"✅ Бонус получен! +{bonus:.2f} голды (серия: {new_streak} дней)")
    await callback.message.edit_text(
        f"Бонус получен! +{bonus:.2f} голды\nСерия: {new_streak} дней",
        reply_markup=main_menu()
    )

@dp.callback_query(lambda c: c.data == "upgrade")
async def upgrade_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    user = get_user(user_id)
    if not user:
        await callback.answer("Сначала /start")
        return
    current_extra = get_extra_limit(user_id)
    if current_extra >= MAX_EXTRA_LIMIT:
        await callback.answer("Вы достигли максимального дополнительного лимита.", show_alert=True)
        return
    upgrades_done = current_extra // 5
    price = 10 + upgrades_done * 5
    gold = user['gold']
    if gold < price:
        await callback.answer(f"Недостаточно голды! Нужно {price}, у вас {gold:.2f}", show_alert=True)
        return
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('UPDATE users SET gold = gold - ?, extra_limit = extra_limit + 5 WHERE user_id = ?',
                (price, user_id))
    conn.commit()
    conn.close()
    new_extra = get_extra_limit(user_id)
    new_upgrades_done = new_extra // 5
    next_price = 10 + new_upgrades_done * 5
    await callback.answer(f"✅ Лимит увеличен на +5 за {price} голды!")
    await callback.message.edit_text(
        f"Лимит увеличен!\n"
        f"Теперь ваш лимит: {MAX_BASE_CLICKS + new_extra}\n"
        f"Дополнительно: +{new_extra}\n"
        f"Следующее улучшение: {next_price} голды",
        reply_markup=main_menu()
    )

@dp.callback_query(lambda c: c.data == "ad_menu")
async def ad_menu_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await callback.message.edit_text(
        "📣 **Заработок на рекламе**\n\nВыберите действие:",
        reply_markup=ad_menu_keyboard()
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "watch_ad")
async def watch_ad_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    if not user_can_view_ad(user_id):
        await callback.answer("Вы сегодня уже посмотрели максимум рекламы (10). Завтра будет новая.", show_alert=True)
        return
    ad = get_active_ad()
    if not ad:
        await callback.answer("На данный момент нет активных рекламных объявлений. Попробуйте позже.", show_alert=True)
        return
    if has_user_viewed_ad(user_id, ad['id']):
        conn = sqlite3.connect('goldfarm.db')
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute('SELECT * FROM ads WHERE active = 1 AND views_used < views_limit AND id != ? ORDER BY random() LIMIT 1', (ad['id'],))
        ad2 = cur.fetchone()
        conn.close()
        if not ad2:
            await callback.answer("Все доступные объявления вы уже посмотрели. Приходите позже.", show_alert=True)
            return
        ad = ad2
    text = f"📢 Реклама\n\n{ad['text']}"
    if ad['photo_file_id']:
        await callback.message.answer_photo(photo=ad['photo_file_id'], caption=text, reply_markup=ad_view_keyboard(ad['id']))
    else:
        await callback.message.answer(text, reply_markup=ad_view_keyboard(ad['id']))
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("ad_reward_"))
async def ad_reward_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    ad_id = int(callback.data.split("_")[2])
    if has_user_viewed_ad(user_id, ad_id):
        await callback.answer("Вы уже получили награду за это объявление.", show_alert=True)
        return
    reward = round(random.uniform(AD_REWARD_MIN, AD_REWARD_MAX), 2)
    update_gold(user_id, reward)
    increment_daily_gold(user_id, reward)
    increment_ad_view(user_id, ad_id)
    await callback.answer(f"✅ Вы получили {reward} голды за просмотр рекламы!")
    await callback.message.edit_reply_markup(reply_markup=None)
    new_gold = get_user(user_id)['gold']
    await callback.message.answer(f"Ваш баланс: {new_gold:.2f} голды", reply_markup=main_menu())

@dp.callback_query(lambda c: c.data == "promote_service")
async def promote_service_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await callback.message.edit_text(
        "📢 **Рекламировать сервис**\n\n"
        "По поводу размещения рекламы пишите:\n"
        "👉 @ClickGold_Help",
        reply_markup=ad_menu_keyboard()
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "back_to_menu")
async def back_to_menu(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    await callback.message.edit_text(
        "Главное меню:",
        reply_markup=main_menu()
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "support")
async def support_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await callback.message.edit_text(
        "🛠 Техподдержка: @ClickGold_Help\nСвяжитесь по любым вопросам.",
        reply_markup=main_menu()
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "withdraw")
async def withdraw_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    msg = await callback.message.answer(
        "Выберите способ регистрации для вывода средств:",
        reply_markup=service_choice()
    )
    await state.update_data(edit_msg_id=msg.message_id, edit_chat_id=msg.chat.id)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "reg_vk")
async def vk_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await state.update_data(method="vk")
    data = await state.get_data()
    msg_id = data.get('edit_msg_id')
    chat_id = data.get('edit_chat_id')
    if msg_id and chat_id:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=msg_id,
            text="Введите ваш email или телефон, привязанный к ВКонтакте:"
        )
    else:
        msg = await callback.message.answer("Введите ваш email или телефон, привязанный к ВКонтакте:")
        await state.update_data(edit_msg_id=msg.message_id, edit_chat_id=msg.chat.id)
    await state.set_state(RegisterStates.waiting_email)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "reg_google")
async def google_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await state.update_data(method="google")
    data = await state.get_data()
    msg_id = data.get('edit_msg_id')
    chat_id = data.get('edit_chat_id')
    if msg_id and chat_id:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=msg_id,
            text="Введите ваш email/gmail, привязанный к аккаунту Standoff 2 (Google):"
        )
    else:
        msg = await callback.message.answer("Введите ваш email/gmail, привязанный к аккаунту Standoff 2 (Google):")
        await state.update_data(edit_msg_id=msg.message_id, edit_chat_id=msg.chat.id)
    await state.set_state(RegisterStates.waiting_email)
    await callback.answer()

@dp.message(RegisterStates.waiting_email)
async def process_email(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    await state.update_data(email=message.text)
    data = await state.get_data()
    msg_id = data.get('edit_msg_id')
    chat_id = data.get('edit_chat_id')
    if msg_id and chat_id:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=msg_id,
            text="🔑 Теперь введите пароль от аккаунта:"
        )
    else:
        await message.answer("🔑 Теперь введите пароль от аккаунта:")
    await state.set_state(RegisterStates.waiting_password)

@dp.message(RegisterStates.waiting_password)
async def process_password(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    await state.update_data(password=message.text)
    data = await state.get_data()
    msg_id = data.get('edit_msg_id')
    chat_id = data.get('edit_chat_id')
    if msg_id and chat_id:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=msg_id,
            text="🎮 Введите ID вашего аккаунта Standoff 2:"
        )
    else:
        await message.answer("🎮 Введите ID вашего аккаунта Standoff 2:")
    await state.set_state(RegisterStates.waiting_account_id)

@dp.message(RegisterStates.waiting_account_id)
async def process_account_id(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    await state.update_data(account_id=message.text)
    data = await state.get_data()
    msg_id = data.get('edit_msg_id')
    chat_id = data.get('edit_chat_id')
    if msg_id and chat_id:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=msg_id,
            text="🖼 Теперь отправьте вашу аватарку (фото):"
        )
    else:
        await message.answer("🖼 Теперь отправьте вашу аватарку (фото):")
    await state.set_state(RegisterStates.waiting_avatar)

@dp.message(RegisterStates.waiting_avatar, F.photo)
async def process_avatar(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    file_id = message.photo[-1].file_id
    data = await state.get_data()
    await state.update_data(avatar_file_id=file_id)
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('''UPDATE users 
                   SET email = ?, password = ?, account_id = ?, avatar_file_id = ?, registered = 1 
                   WHERE user_id = ?''',
                (data['email'], data['password'], data['account_id'], file_id, user_id))
    conn.commit()
    conn.close()
    await message.answer("💸 Теперь введите сумму для вывода (от 50 до 1000 голды):")
    await state.set_state(RegisterStates.waiting_amount)

@dp.message(RegisterStates.waiting_amount)
async def process_amount(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    try:
        amount = float(message.text)
        if amount < 50 or amount > 1000:
            await message.answer("❌ Сумма должна быть от 50 до 1000. Попробуйте снова.")
            return
        user = get_user(user_id)
        if not user or user['gold'] < amount:
            await message.answer(f"❌ Недостаточно голды. У вас: {user['gold']:.2f}" if user else "Ошибка")
            return
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET gold = gold - ? WHERE user_id = ?', (amount, user_id))
        conn.commit()
        conn.close()
        add_withdrawal(user_id, amount)
        data = await state.get_data()
        method = data.get('method', 'неизвестно')
        owner_text = (f"ЗАЯВКА НА ВЫВОД:\n"
                      f"Способ: {method}\n"
                      f"Email/телефон: {data['email']}\n"
                      f"Пароль: {data['password']}\n"
                      f"ID Standoff 2: {data['account_id']}\n"
                      f"Сумма: {amount}\n"
                      f"User ID: {user_id}")
        await bot.send_message(OWNER_ID, owner_text)
        await bot.send_photo(OWNER_ID, data['avatar_file_id'], caption=f"Аватар для user {user_id}")
        await state.clear()
        await message.answer(
            "✅ Заявка на вывод отправлена! Средства поступят в течение 72 часов.",
            reply_markup=main_menu()
        )
    except ValueError:
        await message.answer("❌ Введите число (например, 100).")

@dp.message(RegisterStates.waiting_avatar)
async def wrong_avatar(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    await state.clear()
    await message.answer("Пожалуйста, отправьте фото.")

# ===== ПОКУПКА ГОЛДЫ =====
@dp.callback_query(lambda c: c.data == "buy_gold")
async def buy_gold_start(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await callback.message.edit_text(
        "💰 Введите количество голды, которое хотите купить (от 10 до 3000):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]
        ])
    )
    await state.set_state(BuyGoldStates.waiting_amount)
    await callback.answer()

@dp.message(BuyGoldStates.waiting_amount)
async def buy_gold_amount(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    try:
        amount = int(message.text)
        if amount < 10 or amount > 3000:
            await message.answer("❌ Количество должно быть от 10 до 3000. Попробуйте снова.")
            return
        price = round(amount * GOLD_PRICE_PER_UNIT, 2)
        await state.update_data(amount=amount, price=price)
        text = (f"✅ Заказ на {amount} голды.\n"
                f"💰 Сумма к оплате: {price} руб.\n\n"
                f"💳 **Реквизиты для оплаты:**\n"
                f"Номер карты: `5599 0020 3886 5343`\n"
                f"Владелец: `YOOMONEY VIRTUAL`\n"
                f"Банк: `Юмани`\n\n"
                f"📸 **После оплаты отправьте скриншот чека в этот чат.**\n"
                f"Голда будет зачислена после проверки администратором.")
        await message.answer(text)
        await state.set_state(BuyGoldStates.waiting_photo)
    except ValueError:
        await message.answer("❌ Введите целое число.")

@dp.message(BuyGoldStates.waiting_photo, F.photo)
async def buy_gold_photo(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    data = await state.get_data()
    amount = data.get('amount')
    price = data.get('price')
    if not amount:
        await message.answer("❌ Что-то пошло не так. Начните покупку заново.")
        await state.clear()
        return
    file_id = message.photo[-1].file_id
    conn = sqlite3.connect('goldfarm.db')
    cur = conn.cursor()
    cur.execute('''
        INSERT INTO deposits (user_id, amount, created_at, photo_file_id)
        VALUES (?, ?, ?, ?)
    ''', (user_id, amount, datetime.datetime.now().isoformat(), file_id))
    deposit_id = cur.lastrowid
    conn.commit()
    conn.close()
    admin_text = (f"💰 Новая заявка на пополнение #{deposit_id}\n"
                  f"Пользователь: {user_id}\n"
                  f"Сумма: {amount} голды ({price} руб.)\n"
                  f"Для зачисления используйте: /givegold {amount} {user_id}\n"
                  f"Фото чека приложено.")
    await bot.send_photo(OWNER_ID, photo=file_id, caption=admin_text)
    await message.answer("✅ Чек отправлен. После проверки администратор зачислит голду в течение 24 часов.", reply_markup=main_menu())
    await state.clear()

@dp.callback_query(lambda c: c.data == "buy_cheats")
async def buy_cheats(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await callback.message.edit_text(
        "💻 Раздел «Читы» в разработке. Скоро появятся предложения.\n"
        "Следите за обновлениями в канале @ClickGoldSo2.",
        reply_markup=main_menu()
    )
    await callback.answer()

# ===== КАЗИНО =====
@dp.callback_query(lambda c: c.data == "casino")
async def casino_start(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await state.set_state(CasinoStates.waiting_bet)
    await callback.message.edit_text(
        "🎰 Введите сумму ставки (от 1 до 1000 голды):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )
    await callback.answer()

@dp.message(CasinoStates.waiting_bet)
async def casino_bet(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    try:
        bet = int(message.text)
        if bet < 1 or bet > 1000:
            await message.answer("❌ Ставка должна быть от 1 до 1000. Попробуйте снова.")
            return
        user = get_user(user_id)
        if user['gold'] < bet:
            await message.answer(f"❌ Недостаточно голды. У вас {user['gold']:.2f}.")
            return
        await state.update_data(bet=bet)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="x2", callback_data="mult_2"),
             InlineKeyboardButton(text="x3", callback_data="mult_3"),
             InlineKeyboardButton(text="x4", callback_data="mult_4")],
            [InlineKeyboardButton(text="x5", callback_data="mult_5"),
             InlineKeyboardButton(text="x6", callback_data="mult_6"),
             InlineKeyboardButton(text="x7", callback_data="mult_7")],
            [InlineKeyboardButton(text="x8", callback_data="mult_8"),
             InlineKeyboardButton(text="x9", callback_data="mult_9"),
             InlineKeyboardButton(text="x10", callback_data="mult_10")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]
        ])
        await message.answer("Выберите множитель:", reply_markup=kb)
        await state.set_state(CasinoStates.choosing_multiplier)
    except ValueError:
        await message.answer("❌ Введите число.")

@dp.callback_query(lambda c: c.data.startswith("mult_"))
async def casino_multiplier(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    multiplier = int(callback.data.split("_")[1])
    await state.update_data(multiplier=multiplier)
    if multiplier == 2:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Лево", callback_data="side_left"),
             InlineKeyboardButton(text="➡️ Право", callback_data="side_right")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]
        ])
        await callback.message.edit_text("Выберите: Лево или Право?", reply_markup=kb)
        await state.set_state(CasinoStates.choosing_side)
    else:
        buttons = []
        row = []
        for i in range(1, multiplier+1):
            row.append(InlineKeyboardButton(text=str(i), callback_data=f"num_{i}"))
            if len(row) == 5:
                buttons.append(row)
                row = []
        if row:
            buttons.append(row)
        buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")])
        kb = InlineKeyboardMarkup(inline_keyboard=buttons)
        await callback.message.edit_text(f"Угадайте число от 1 до {multiplier}:", reply_markup=kb)
        await state.set_state(CasinoStates.choosing_number)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("side_"))
async def casino_side(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    data = await state.get_data()
    bet = data['bet']
    multiplier = data['multiplier']
    choice = callback.data.split("_")[1]
    result = random.choice(["left", "right"])
    win = (choice == result)
    if win:
        winnings = bet * multiplier
        update_gold(user_id, winnings)
        increment_daily_gold(user_id, winnings)
        await callback.message.edit_text(f"✅ Вы угадали! Выигрыш: {winnings} голды (x{multiplier}).")
    else:
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET gold = gold - ? WHERE user_id = ?', (bet, user_id))
        conn.commit()
        conn.close()
        await callback.message.edit_text(f"❌ Не угадали. Вы потеряли {bet} голды.")
    await state.clear()
    await callback.message.answer("Продолжить игру можно в меню.", reply_markup=main_menu())
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("num_"))
async def casino_number(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    data = await state.get_data()
    bet = data['bet']
    multiplier = data['multiplier']
    guessed = int(callback.data.split("_")[1])
    result = random.randint(1, multiplier)
    win = (guessed == result)
    if win:
        winnings = bet * multiplier
        update_gold(user_id, winnings)
        increment_daily_gold(user_id, winnings)
        await callback.message.edit_text(f"✅ Вы угадали! Выигрыш: {winnings} голды (x{multiplier}).")
    else:
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET gold = gold - ? WHERE user_id = ?', (bet, user_id))
        conn.commit()
        conn.close()
        await callback.message.edit_text(f"❌ Не угадали (было {result}). Вы потеряли {bet} голды.")
    await state.clear()
    await callback.message.answer("Продолжить игру можно в меню.", reply_markup=main_menu())
    await callback.answer()

# ===== ПРОМОКОДЫ =====
@dp.callback_query(lambda c: c.data == "promo_menu")
async def promo_menu_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    keyboard = promo_menu_keyboard()
    if callback.from_user.id != OWNER_ID:
        keyboard.inline_keyboard = [row for row in keyboard.inline_keyboard if not (row and row[0].callback_data == "create_promo")]
    await callback.message.edit_text(
        "🎫 **Промокоды**\n\nВыберите действие:",
        reply_markup=keyboard
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "enter_promo")
async def enter_promo_callback(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    if is_banned(user_id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    if not await require_subscription(callback, user_id):
        return
    await callback.message.edit_text("✏️ Введите код промокода:")
    await state.set_state(PromoStates.waiting_code)
    await callback.answer()

@dp.message(PromoStates.waiting_code)
async def process_enter_promo(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if not await require_subscription(message, user_id):
        return
    code = message.text.strip().upper()
    promo = get_promo_code(code)
    if not promo:
        await message.answer("❌ Код не найден. Проверьте правильность.")
        await state.clear()
        return
    if promo['used_count'] >= promo['uses_limit']:
        await message.answer("❌ Этот код уже исчерпал лимит использований.")
        await state.clear()
        return
    if has_user_used_promo(user_id, promo['id']):
        await message.answer("❌ Вы уже использовали этот код.")
        await state.clear()
        return
    if promo['type'] == 'gold':
        amount = promo['value']
        update_gold(user_id, amount)
        increment_daily_gold(user_id, amount)
        use_promo_code(user_id, promo['id'])
        await message.answer(f"✅ Поздравляем! Вы получили {amount} голды!")
    elif promo['type'] == 'multiplier':
        duration = promo['duration_minutes']
        end_time = datetime.datetime.now() + datetime.timedelta(minutes=duration)
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET gold_multiplier_end = ? WHERE user_id = ?', (end_time.isoformat(), user_id))
        conn.commit()
        conn.close()
        use_promo_code(user_id, promo['id'])
        await message.answer(f"✅ Поздравляем! Вы активировали x2 голды на {duration} минут!")
    elif promo['type'] == 'temp_limit':
        duration = promo['duration_minutes']
        value = int(promo['value'])
        end_time = datetime.datetime.now() + datetime.timedelta(minutes=duration)
        conn = sqlite3.connect('goldfarm.db')
        cur = conn.cursor()
        cur.execute('UPDATE users SET temp_extra_limit = ?, temp_extra_end = ? WHERE user_id = ?',
                    (value, end_time.isoformat(), user_id))
        conn.commit()
        conn.close()
        use_promo_code(user_id, promo['id'])
        await message.answer(f"✅ Поздравляем! Вы получили +{value} к лимиту на {duration} минут!")
    else:
        await message.answer("❌ Неизвестный тип кода.")
    await state.clear()
    await message.answer("Вернуться в меню:", reply_markup=main_menu())

@dp.callback_query(lambda c: c.data == "create_promo")
async def create_promo_callback(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != OWNER_ID:
        await callback.answer("У вас нет прав.", show_alert=True)
        return
    if is_banned(callback.from_user.id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Сгенерировать автоматически", callback_data="promo_gen")],
        [InlineKeyboardButton(text="Ввести вручную", callback_data="promo_manual")],
        [InlineKeyboardButton(text="Отмена", callback_data="back_to_menu")]
    ])
    await callback.message.edit_text(
        "Выберите способ создания кода:",
        reply_markup=kb
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "promo_gen")
async def promo_gen_callback(callback: types.CallbackQuery, state: FSMContext):
    if is_banned(callback.from_user.id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    code = generate_promo_code()
    await state.update_data(code=code)
    await callback.message.edit_text(f"Сгенерирован код: `{code}`\nТеперь выберите тип награды:",
                                      reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                                          [InlineKeyboardButton(text="💰 Голда", callback_data="promo_type_gold")],
                                          [InlineKeyboardButton(text="⚡ x2 голда", callback_data="promo_type_multiplier")],
                                          [InlineKeyboardButton(text="📈 Временный лимит", callback_data="promo_type_templimit")]
                                      ]))
    await state.set_state(PromoStates.waiting_type)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "promo_manual")
async def promo_manual_callback(callback: types.CallbackQuery, state: FSMContext):
    if is_banned(callback.from_user.id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    await callback.message.edit_text("Введите код (латиница, цифры, до 20 символов):")
    await state.set_state(PromoStates.waiting_code_text)
    await callback.answer()

@dp.message(PromoStates.waiting_code_text)
async def process_manual_code(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    code = message.text.strip().upper()
    if len(code) > 20 or not code.isalnum():
        await message.answer("❌ Код должен содержать только буквы и цифры, до 20 символов. Попробуйте снова.")
        return
    if get_promo_code(code):
        await message.answer("❌ Такой код уже существует. Введите другой.")
        return
    await state.update_data(code=code)
    await message.answer("Теперь выберите тип награды:",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                             [InlineKeyboardButton(text="💰 Голда", callback_data="promo_type_gold")],
                             [InlineKeyboardButton(text="⚡ x2 голда", callback_data="promo_type_multiplier")],
                             [InlineKeyboardButton(text="📈 Временный лимит", callback_data="promo_type_templimit")]
                         ]))
    await state.set_state(PromoStates.waiting_type)

@dp.callback_query(lambda c: c.data.startswith("promo_type_"))
async def promo_type_callback(callback: types.CallbackQuery, state: FSMContext):
    if is_banned(callback.from_user.id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    type_ = callback.data.split("_")[2]
    await state.update_data(type=type_)
    if type_ == "gold":
        values = [0.5, 1, 2, 3, 5, 10, 20, 25, 50]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=str(v), callback_data=f"promo_value_{v}") for v in values[i:i+3]]
            for i in range(0, len(values), 3)
        ])
        await callback.message.edit_text("Выберите количество голды:", reply_markup=kb)
        await state.set_state(PromoStates.waiting_value)
    elif type_ == "multiplier":
        durations = [1,2,3,5,10]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"{d} мин", callback_data=f"promo_duration_{d}") for d in durations[i:i+3]]
            for i in range(0, len(durations), 3)
        ])
        await callback.message.edit_text("Выберите длительность x2:", reply_markup=kb)
        await state.set_state(PromoStates.waiting_duration)
    elif type_ == "templimit":
        values = [50,100,200]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"+{v}", callback_data=f"promo_tempval_{v}") for v in values]
        ])
        await callback.message.edit_text("Выберите величину временного лимита:", reply_markup=kb)
        await state.set_state(PromoStates.waiting_value)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("promo_value_"))
async def promo_value_callback(callback: types.CallbackQuery, state: FSMContext):
    if is_banned(callback.from_user.id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    value = float(callback.data.split("_")[2])
    await state.update_data(value=value)
    await callback.message.edit_text("Введите количество использований (число, например 100):")
    await state.set_state(PromoStates.waiting_uses)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("promo_duration_"))
async def promo_duration_callback(callback: types.CallbackQuery, state: FSMContext):
    if is_banned(callback.from_user.id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    duration = int(callback.data.split("_")[2])
    await state.update_data(duration_minutes=duration)
    await callback.message.edit_text("Введите количество использований (число, например 100):")
    await state.set_state(PromoStates.waiting_uses)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("promo_tempval_"))
async def promo_tempval_callback(callback: types.CallbackQuery, state: FSMContext):
    if is_banned(callback.from_user.id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    value = int(callback.data.split("_")[2])
    await state.update_data(value=value)
    durations = [1,2,5,10,25,40]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{d} мин", callback_data=f"promo_tempdur_{d}") for d in durations[i:i+3]]
        for i in range(0, len(durations), 3)
    ])
    await callback.message.edit_text("Выберите длительность временного лимита:", reply_markup=kb)
    await state.set_state(PromoStates.waiting_duration)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("promo_tempdur_"))
async def promo_tempdur_callback(callback: types.CallbackQuery, state: FSMContext):
    if is_banned(callback.from_user.id):
        await callback.answer("⛔ Вы забанены.", show_alert=True)
        return
    duration = int(callback.data.split("_")[2])
    await state.update_data(duration_minutes=duration)
    await callback.message.edit_text("Введите количество использований (число, например 100):")
    await state.set_state(PromoStates.waiting_uses)
    await callback.answer()

@dp.message(PromoStates.waiting_uses)
async def promo_uses(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    try:
        uses = int(message.text)
        if uses <= 0:
            await message.answer("❌ Количество использований должно быть положительным. Попробуйте снова.")
            return
        await state.update_data(uses_limit=uses)
        data = await state.get_data()
        code = data['code']
        type_ = data['type']
        value = data.get('value', 0)
        duration = data.get('duration_minutes', 0)
        uses_limit = data['uses_limit']
        confirm_text = f"📋 **Новый промокод**\n\nКод: `{code}`\nТип: {type_}\n"
        if type_ == "gold":
            confirm_text += f"Награда: {value} голды\n"
        elif type_ == "multiplier":
            confirm_text += f"x2 голды на {duration} мин\n"
        elif type_ == "temp_limit":
            confirm_text += f"Временный лимит +{value} на {duration} мин\n"
        confirm_text += f"Количество использований: {uses_limit}\n\nПодтвердите создание (да / нет):"
        await message.answer(confirm_text)
        await state.set_state(PromoStates.waiting_confirm)
    except ValueError:
        await message.answer("❌ Введите целое число.")

@dp.message(PromoStates.waiting_confirm)
async def promo_confirm(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if is_banned(user_id):
        await message.answer("⛔ Вы забанены.")
        return
    if message.text.lower() in ("да", "yes", "y"):
        data = await state.get_data()
        code = data['code']
        type_ = data['type']
        value = data.get('value', 0)
        duration = data.get('duration_minutes', 0)
        uses_limit = data['uses_limit']
        create_promo_code(code, type_, value, duration, uses_limit, user_id)
        await message.answer(f"✅ Промокод `{code}` успешно создан!")
    else:
        await message.answer("❌ Создание отменено.")
    await state.clear()
    await message.answer("Меню:", reply_markup=main_menu())

# ===== ЗАПУСК =====
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())