import os, asyncio, logging, sqlite3
from datetime import datetime
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv

load_dotenv()
TOKEN=os.getenv("BOT_TOKEN","").strip()
ADMIN_ID=int(os.getenv("ADMIN_ID","0") or 0)
RATE=float(os.getenv("COMMISSION_PERCENT","1"))
PORT=int(os.getenv("PORT","10000"))
DB=os.getenv("DB_PATH","payuz.db")
if not TOKEN: raise RuntimeError("BOT_TOKEN kiritilmagan")
logging.basicConfig(level=logging.INFO)
bot=Bot(TOKEN); dp=Dispatcher()

def money(n): return f"{n:,.0f}".replace(","," ")
def init():
    with sqlite3.connect(DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,amount REAL,fee REAL,total REAL,description TEXT,status TEXT DEFAULT 'pending',created_at TEXT)""")
def menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧾 To‘lov so‘rovi",callback_data="new")],
        [InlineKeyboardButton(text="📋 Buyurtmalarim",callback_data="mine")],
        [InlineKeyboardButton(text="ℹ️ Yordam",callback_data="help")]])

@dp.message(CommandStart())
async def start(m):
    await m.answer("Zombe Pay botiga xush kelibsiz. To‘lov so‘rovi yaratish uchun /order summa izoh yuboring.",reply_markup=menu())

@dp.message(Command("order"))
async def order(m):
    a=(m.text or "").split(maxsplit=2)
    if len(a)<3:
        await m.answer("Format: /order summa izoh\nMisol: /order 50000 Kitob"); return
    try:
        amount=float(a[1].replace(",",".")); assert 0<amount<=100000000
    except:
        await m.answer("Summani to‘g‘ri kiriting."); return
    desc=a[2][:200]; fee=round(amount*RATE/100,2); total=amount+fee
    with sqlite3.connect(DB) as c:
        cur=c.execute("INSERT INTO orders(user_id,amount,fee,total,description,created_at) VALUES(?,?,?,?,?,?)",(m.from_user.id,amount,fee,total,desc,datetime.utcnow().isoformat()))
        oid=cur.lastrowid
    await m.answer(f"✅ So‘rov #{oid} yaratildi.\n{desc}\nSumma: {money(amount)} so‘m\nKomissiya: {money(fee)} so‘m\nJami: {money(total)} so‘m\nHolati: tekshirilmoqda.")
    if ADMIN_ID:
        kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Tasdiqlash",callback_data=f"ok:{oid}"),InlineKeyboardButton(text="Rad etish",callback_data=f"no:{oid}")]])
        await bot.send_message(ADMIN_ID,f"Yangi so‘rov #{oid}\nUser ID: {m.from_user.id}\n{desc}\nJami: {money(total)} so‘m",reply_markup=kb)

@dp.callback_query(F.data=="new")
async def new(c): await c.message.answer("Format: /order summa izoh"); await c.answer()
@dp.callback_query(F.data=="help")
async def help(c): await c.message.answer("Buyurtma: /order summa izoh"); await c.answer()
@dp.callback_query(F.data=="mine")
async def mine(c):
    with sqlite3.connect(DB) as con: rows=con.execute("SELECT id,total,description,status FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10",(c.from_user.id,)).fetchall()
    await c.message.answer("\n".join([f"#{r[0]} {r[2]} — {money(r[1])} so‘m — {r[3]}" for r in rows]) or "Buyurtmalar yo‘q.")
    await c.answer()
async def status(c,approved):
    if not ADMIN_ID or c.from_user.id!=ADMIN_ID: await c.answer("Ruxsat yo‘q",show_alert=True); return
    oid=int(c.data.split(":")[1]); st="approved" if approved else "rejected"
    with sqlite3.connect(DB) as con:
        row=con.execute("SELECT user_id FROM orders WHERE id=?",(oid,)).fetchone()
        if row: con.execute("UPDATE orders SET status=? WHERE id=?",(st,oid))
    if row:
        await bot.send_message(row[0],f"So‘rov #{oid}: {st}")
        await c.message.edit_reply_markup(reply_markup=None)
    await c.answer("Bajarildi" if row else "Topilmadi")
@dp.callback_query(F.data.startswith("ok:"))
async def ok(c): await status(c,True)
@dp.callback_query(F.data.startswith("no:"))
async def no(c): await status(c,False)
@dp.message(Command("admin"))
async def admin(m):
    if m.from_user.id==ADMIN_ID and ADMIN_ID:
        with sqlite3.connect(DB) as c: n=c.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        await m.answer(f"Jami so‘rovlar: {n}")

async def health(req): return web.Response(text="Zombe Pay is running")
async def main():
    init()
    app=web.Application(); app.router.add_get("/",health); app.router.add_get("/health",health)
    runner=web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner,"0.0.0.0",PORT).start()
    await dp.start_polling(bot)
if __name__=="__main__": asyncio.run(main())
