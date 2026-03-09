import telebot
import requests
import sqlite3
from telebot import types

# ---------- إعدادات البوت ----------
TOKEN = "8055764932:AAHMMlmEL9IHAdY9BTHpuhbgZixvhqnRkcw"
API_KEY = "12c592ec22321500278a44fcb11467c7"
API_URL = "https://fast70.com/api/v2"
ADMIN_ID = 6784820019
NETWORK_WALLET = "TWe4mK6ZbQeyaDqnVM7ix1sgSYgUvayZpG"
BINANCE_ID = "782102873"

bot = telebot.TeleBot(TOKEN)

# ---------- قاعدة البيانات ----------
db = sqlite3.connect("users.db", check_same_thread=False)
cursor = db.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY,
    balance REAL
)
""")
db.commit()

def get_user(user_id):
    cursor.execute("SELECT * FROM users WHERE id=?", (user_id,))
    user = cursor.fetchone()
    if not user:
        cursor.execute("INSERT INTO users VALUES (?,?)", (user_id,0))
        db.commit()
        return (user_id,0)
    return user

# ---------- لوحة المستخدم ----------
def menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("📊 رصيدي", "📦 كل الخدمات")
    markup.row("🚀 إرسال طلب", "📈 حالة الطلب")
    markup.row("💳 شحن الرصيد")
    return markup

# ---------- البداية ----------
@bot.message_handler(commands=['start'])
def start(message):
    get_user(message.from_user.id)
    bot.send_message(message.chat.id, "مرحبا بك في بوت خدمات السوشيال 🚀", reply_markup=menu())

# ---------- الرصيد ----------
@bot.message_handler(func=lambda m: m.text=="📊 رصيدي")
def balance(message):
    user=get_user(message.from_user.id)
    bot.send_message(message.chat.id, f"💰 رصيدك: {user[1]}$")

# ---------- كل الخدمات ----------
@bot.message_handler(func=lambda m: m.text=="📦 كل الخدمات")
def services(message):
    data={"key":API_KEY,"action":"services"}
    r=requests.post(API_URL,data=data).json()
    markup = types.InlineKeyboardMarkup(row_width=2)
    networks = set([s['name'].split()[0].lower() for s in r])
    for n in networks:
        markup.add(types.InlineKeyboardButton(n.capitalize(), callback_data=f"net_{n}"))
    bot.send_message(message.chat.id, "اختر الشبكة:", reply_markup=markup)

# ---------- اختيار شبكة ----------
@bot.callback_query_handler(func=lambda call: call.data.startswith('net_'))
def network(call):
    net = call.data[4:]
    data={"key":API_KEY,"action":"services"}
    services=requests.post(API_URL,data=data).json()
    markup = types.InlineKeyboardMarkup(row_width=1)
    for s in services:
        if net in s['name'].lower():
            markup.add(types.InlineKeyboardButton(f"{s['name']} ({s['rate']}$)", callback_data=f"srv_{s['service']}"))
    bot.send_message(call.message.chat.id, f"اختر الخدمة في {net.capitalize()}:", reply_markup=markup)

# ---------- اختيار خدمة ----------
@bot.callback_query_handler(func=lambda call: call.data.startswith('srv_'))
def choose_service(call):
    service_id = call.data[4:]
    msg = bot.send_message(call.message.chat.id, f"أرسل الرابط والكمية لطلب الخدمة {service_id} هكذا:\nlink quantity")
    bot.register_next_step_handler(msg, send_order, service_id)

# ---------- إرسال طلب مع زيادة 0.3$ ----------
def send_order(message, service_id):
    try:
        link,quantity=message.text.split()
        quantity = int(quantity)
        # جلب تفاصيل الخدمة
        data_services={"key":API_KEY,"action":"services"}
        services=requests.post(API_URL,data=data_services).json()
        price = 0
        for s in services:
            if str(s['service']) == service_id:
                price = float(s['rate'])
                break
        final_price = price + 0.3
        total = final_price * quantity

        confirm_msg = bot.send_message(message.chat.id,
            f"💲 السعر النهائي للوحدة: {final_price}$\n💰 المجموع: {total}$\n\nلإتمام الطلب أرسل: طلب"
        )
        bot.register_next_step_handler(confirm_msg, confirm_order, service_id, link, quantity, total)

    except:
        bot.send_message(message.chat.id,"❌ خطأ في الطلب")

def confirm_order(message, service_id, link, quantity, total):
    if message.text.lower() != "طلب":
        bot.send_message(message.chat.id,"❌ تم إلغاء الطلب")
        return
    data={
        "key":API_KEY,
        "action":"add",
        "service":service_id,
        "link":link,
        "quantity":quantity
    }
    r=requests.post(API_URL,data=data).json()
    bot.send_message(message.chat.id,
        f"✅ طلبك ناجح وقيد المراجعة\n🆔 {r.get('order','')}\n💰 المجموع: {total}$"
    )
    bot.send_message(ADMIN_ID,
        f"📌 طلب جديد\nالمستخدم: {message.from_user.id}\nالخدمة: {service_id}\nالرابط: {link}\nالكمية: {quantity}\nالمبلغ: {total}$"
    )

# ---------- حالة الطلب ----------
@bot.message_handler(func=lambda m:m.text=="📈 حالة الطلب")
def status(message):
    msg=bot.send_message(message.chat.id,"ارسل رقم الطلب")
    bot.register_next_step_handler(msg, check_status)

def check_status(message):
    data={"key":API_KEY,"action":"status","order":message.text}
    r=requests.post(API_URL,data=data).json()
    bot.send_message(message.chat.id,f"📊 حالة الطلب\nالحالة: {r['status']}\nالبدء: {r['start_count']}\nالمتبقي: {r['remains']}")

# ---------- شحن الرصيد ----------
@bot.message_handler(func=lambda m: m.text=="💳 شحن الرصيد")
def recharge(message):
    bot.send_message(
        message.chat.id,
        f"💳 شحن الرصيد\nID الشبكة: {BINANCE_ID}\nرابط المحفظة (TRC20): {NETWORK_WALLET}\n\n"
        "حول المبلغ اللي تحب تشحنه، ومن بعد أرسل صورة الدفع مع اسم المستخدم الخاص بك."
    )

# --- استلام صورة الدفع ---
@bot.message_handler(content_types=['photo'])
def receive_payment(message):
    user_name = message.caption if message.caption else message.from_user.username
    file_id = message.photo[-1].file_id
    file_info = bot.get_file(file_id)
    file_url = f"https://api.telegram.org/file/bot{TOKEN}/{file_info.file_path}"

    # إشعار للأدمن
    bot.send_message(
        ADMIN_ID,
        f"💰 طلب شحن جديد\nالمستخدم: {user_name}\nID الشبكة: {BINANCE_ID}\n"
        f"المحفظة: {NETWORK_WALLET}\nصورة الدفع: {file_url}"
    )

    bot.send_message(message.chat.id,"⏳ تم استلام صورة الدفع، سيتم مراجعة الدفع يدوياً من قبل الإدارة")

# ---------- إضافة رصيد يدوي (للأدمن) ----------
@bot.message_handler(commands=['add'])
def add_balance(message):
    if message.from_user.id!=ADMIN_ID:
        return
    _,user_id,amount=message.text.split()
    cursor.execute("UPDATE users SET balance = balance + ? WHERE id=?", (amount,user_id))
    db.commit()
    bot.send_message(user_id,f"✅ تم إضافة {amount}$ إلى رصيدك")

bot.infinity_polling()