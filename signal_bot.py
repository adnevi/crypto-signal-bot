#!/usr/bin/env python3
import logging, requests
from datetime import datetime, timezone
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes
from telegram.constants import ParseMode

BOT_TOKEN     = "8862540493:AAFXiMwplk81YErBGqymK9cRcNwq6BUL1Mg"
GROUP_CHAT_ID = -5179991451
OWNER_USER_ID = 6090688489

logging.basicConfig(format="%(asctime)s | %(levelname)s | %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


def fetch_token_data(address):
    try:
        url = f"https://api.dexscreener.com/latest/dex/tokens/{address}"
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        pairs = r.json().get("pairs")
        if not pairs:
            return None
        return sorted(pairs, key=lambda p: float((p.get("liquidity") or {}).get("usd", 0) or 0), reverse=True)[0]
    except Exception as e:
        logger.error(f"DexScreener error: {e}")
        return None


def format_mc(n):
    n = float(n or 0)
    if n >= 1_000_000_000: return f"${n/1_000_000_000:.2f}B"
    if n >= 1_000_000:     return f"${n/1_000_000:.2f}M"
    if n >= 1_000:         return f"${n/1_000:.1f}K"
    return "$0"


def parse_token(pair, address):
    base = pair.get("baseToken", {})
    mc = float(pair.get("marketCap") or pair.get("fdv") or 0)
    created_at = pair.get("pairCreatedAt")
    if created_at:
        delta = datetime.now(tz=timezone.utc) - datetime.fromtimestamp(created_at/1000, tz=timezone.utc)
        d, h = delta.days, delta.seconds // 3600
        age = f"{h} שעות" if d == 0 else f"{d} ימים" if d < 30 else f"{d//30} חודשים"
    else:
        age = "לא ידוע"
    return {
        "name": base.get("name", "Unknown"),
        "symbol": base.get("symbol", "???"),
        "chain": pair.get("chainId", "solana").capitalize(),
        "address": address,
        "mc": mc,
        "age": age,
    }


def build_caption(token):
    addr = token["address"]
    ds_url    = f"https://dexscreener.com/solana/{addr}"
    axiom_url = f"https://axiom.trade/t/{addr}"
    return (
        f"🚀 שם המטבע: *{token['name']}* (${token['symbol']})\n"
        f"הרשת: `{token['chain']}`\n"
        f"המארקט קאפ: `{format_mc(token['mc'])}`\n"
        f"הגיל: `{token['age']}`\n"
        f"הכתובת:\n`{addr}`\n\n"
        f"🔎 [DexScreener]({ds_url})  |  ⚡ [Axiom]({axiom_url})"
    )


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """מקבל תמונה + כתובת בכיתוב."""
    user_id = update.effective_user.id
    if user_id != OWNER_USER_ID:
        return

    caption = (update.message.caption or "").strip()
    if not (32 <= len(caption) <= 44 and caption.isalnum()):
        await update.message.reply_text("❓ שלח את הכתובת בכיתוב של התמונה.")
        return

    await update.message.reply_text("⏳ שולף נתונים...")

    pair = fetch_token_data(caption)
    if not pair:
        await update.message.reply_text("❌ לא נמצאו נתונים. בדוק שהכתובת תקינה.")
        return

    token = parse_token(pair, caption)
    photo = update.message.photo[-1].file_id

    await context.bot.send_photo(
        chat_id=GROUP_CHAT_ID,
        photo=photo,
        caption=build_caption(token),
        parse_mode=ParseMode.MARKDOWN
    )

    await update.message.reply_text(
        f"✅ האיתות של *{token['name']}* נשלח!",
        parse_mode=ParseMode.MARKDOWN
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """מקבל כתובת בלבד — שולח בלי תמונה."""
    user_id = update.effective_user.id
    text = (update.message.text or "").strip()

    if user_id != OWNER_USER_ID:
        await update.message.reply_text("⛔ אין לך הרשאה.")
        return

    if not (32 <= len(text) <= 44 and text.isalnum()):
        await update.message.reply_text("❓ שלח כתובת מטבע Solana תקינה, או שלח תמונה עם הכתובת בכיתוב.")
        return

    await update.message.reply_text("⏳ שולף נתונים...")

    pair = fetch_token_data(text)
    if not pair:
        await update.message.reply_text("❌ לא נמצאו נתונים.")
        return

    token = parse_token(pair, text)

    await context.bot.send_message(
        chat_id=GROUP_CHAT_ID,
        text=build_caption(token),
        parse_mode=ParseMode.MARKDOWN
    )

    await update.message.reply_text(
        f"✅ האיתות של *{token['name']}* נשלח!",
        parse_mode=ParseMode.MARKDOWN
    )


def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    print("🤖 הבוט פועל! שלח תמונה עם כתובת בכיתוב.")
    app.run_polling()

if __name__ == "__main__":
    main()
