import os
import logging

from dotenv import load_dotenv
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    CallbackQueryHandler,
)

from data_signals import get_ohlcv, add_indicators, generate_signal

# -----------------------------
#  ENV + LOGGING
# -----------------------------
load_dotenv()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

# -----------------------------
#  /start
# -----------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "👋 Hey, I'm your FREE trading bot.\n\n"
        "I can give simple signals using EMA + RSI + MACD.\n\n"
        "Commands:\n"
        "• /signal SYMBOL TIMEFRAME – get a signal\n"
        "  e.g. /signal AAPL 1h\n"
        "• /raw SYMBOL TIMEFRAME – see raw numbers\n"
        "• /panel – tap buttons instead of typing\n"
    )
    await update.message.reply_text(msg)


# -----------------------------
#  /raw - raw data for nerds
# -----------------------------
async def raw_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if len(context.args) < 2:
            await update.message.reply_text(
                "Usage: /raw SYMBOL TIMEFRAME\nExample: /raw AAPL 1h"
            )
            return

        symbol = context.args[0].upper()
        timeframe = context.args[1]

        tf_map = {
            "1h": ("1h", "60d"),
            "4h": ("1h", "180d"),
            "1d": ("1d", "365d"),
        }
        interval, lookback = tf_map.get(timeframe, ("1h", "60d"))

        await update.message.reply_text(f"📡 Getting RAW data for {symbol} ({timeframe})...")

        df = get_ohlcv(symbol, interval=interval, lookback=lookback)
        df = add_indicators(df)
        sig = generate_signal(df)

        msg = (
            f"RAW SIGNAL — {symbol} ({timeframe})\n\n"
            f"Signal: {sig['signal']}\n"
            f"Price: {sig['price']}\n"
            f"EMA Fast: {sig['ema_fast']}\n"
            f"EMA Slow: {sig['ema_slow']}\n"
            f"RSI: {sig['rsi']}\n"
            f"MACD Hist: {sig['macd_hist']}\n"
            f"Support: {sig['support']}\n"
            f"Resistance: {sig['resistance']}\n"
            f"Stop Loss: {sig['stop_loss']}\n"
            f"Take Profit: {sig['take_profit']}\n"
        )

        await update.message.reply_text(msg)

    except Exception as e:
        logging.exception("Error in /raw")
        await update.message.reply_text(f"Error: {e}")


# -----------------------------
#  /signal - beginner friendly
# -----------------------------
async def signal_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        # 1) Make sure they passed symbol + timeframe
        if len(context.args) < 2:
            await update.message.reply_text(
                "Usage: /signal SYMBOL TIMEFRAME\nExample: /signal AAPL 1h"
            )
            return

        symbol = context.args[0].upper()
        timeframe = context.args[1]

        # 2) Map timeframe to yfinance interval/period
        tf_map = {
            "1h": ("1h", "60d"),
            "4h": ("1h", "180d"),
            "1d": ("1d", "365d"),
        }
        interval, lookback = tf_map.get(timeframe, ("1h", "60d"))

        await update.message.reply_text(f"📡 Getting {symbol} ({timeframe})...")

        # 3) Get data + indicators + signal
        df = get_ohlcv(symbol, interval=interval, lookback=lookback)
        df = add_indicators(df)
        sig = generate_signal(df)

        # 4) Extract values
        signal_text = sig["signal"]
        price = float(sig["price"])
        ema_fast = float(sig["ema_fast"])
        ema_slow = float(sig["ema_slow"])
        rsi_val = float(sig["rsi"])
        macd_hist = float(sig["macd_hist"])
        sl = sig.get("stop_loss")
        tp = sig.get("take_profit")

        # 5) Fallback SL/TP so they are NEVER None
        if sl is None or tp is None:
            if signal_text == "BUY":
                sl = round(price * 0.97, 4)
                tp = round(price * 1.03, 4)
            elif signal_text == "SELL":
                sl = round(price * 1.03, 4)
                tp = round(price * 0.97, 4)
            else:  # HOLD / WAIT
                sl = round(price * 0.97, 4)
                tp = round(price * 1.03, 4)

        # 6) Emoji signal
        if signal_text == "BUY":
            sig_line = "🟢 BUY"
        elif signal_text == "SELL":
            sig_line = "🔴 SELL"
        else:
            sig_line = "🟡 WAIT"

        # 7) Trend label
        trend = "Up" if ema_fast > ema_slow else "Down"

        # 8) Momentum label
        momentum = "Bullish" if macd_hist > 0 else "Bearish"

        # 9) RSI label
        if rsi_val > 70:
            rsi_zone = "High (Overbought)"
        elif rsi_val < 30:
            rsi_zone = "Low (Oversold)"
        else:
            rsi_zone = "Normal"

        # 10) Plan line
        if signal_text == "BUY":
            plan_line = "Look for buys while above support."
        elif signal_text == "SELL":
            plan_line = "Look for sells while below resistance."
        else:
            plan_line = "Best to wait. No clear edge."

        # 11) Final short message
        msg = (
            f"📊 {symbol} — {timeframe}\n\n"
            f"Signal: {sig_line}\n"
            f"Price: {round(price, 4)}\n\n"
            f"Quick view:\n"
            f"• Trend: {trend}\n"
            f"• Momentum: {momentum}\n"
            f"• RSI: {round(rsi_val, 1)} ({rsi_zone})\n\n"
            f"Plan:\n"
            f"• Stop loss: {sl}\n"
            f"• Take profit: {tp}\n"
            f"• {plan_line}\n\n"
            f"⚠️ Not financial advice. Use your own risk."
        )

        await update.message.reply_text(msg)

    except Exception as e:
        logging.exception("Error in /signal")
        await update.message.reply_text(f"Error: {e}")


# -----------------------------
#  /panel - button menu
# -----------------------------
async def panel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Shows buttons so you can tap instead of typing.
    """
    keyboard = [
        [
            InlineKeyboardButton("AAPL 1h", callback_data="AAPL|1h"),
            InlineKeyboardButton("AAPL 4h", callback_data="AAPL|4h"),
            InlineKeyboardButton("AAPL 1d", callback_data="AAPL|1d"),
        ],
        [
            InlineKeyboardButton("SPY 1h", callback_data="SPY|1h"),
            InlineKeyboardButton("SPY 4h", callback_data="SPY|4h"),
            InlineKeyboardButton("SPY 1d", callback_data="SPY|1d"),
        ],
        [
            InlineKeyboardButton("BTC-USD 1h", callback_data="BTC-USD|1h"),
            InlineKeyboardButton("BTC-USD 4h", callback_data="BTC-USD|4h"),
            InlineKeyboardButton("BTC-USD 1d", callback_data="BTC-USD|1d"),
        ],
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "Tap a button to get a signal:", reply_markup=reply_markup
    )


# -----------------------------
#  Button handler for /panel
# -----------------------------
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Called when user taps a button like 'AAPL 1h'.
    """
    query = update.callback_query
    await query.answer()

    data = query.data  # e.g. "AAPL|1h"
    try:
        symbol, timeframe = data.split("|")
    except ValueError:
        await query.message.reply_text("Button data error.")
        return

    tf_map = {
        "1h": ("1h", "60d"),
        "4h": ("1h", "180d"),
        "1d": ("1d", "365d"),
    }
    interval, lookback = tf_map.get(timeframe, ("1h", "60d"))

    await query.message.reply_text(f"📡 Getting {symbol} ({timeframe})...")

    try:
        df = get_ohlcv(symbol, interval=interval, lookback=lookback)
        df = add_indicators(df)
        sig = generate_signal(df)

        signal_text = sig["signal"]
        price = float(sig["price"])
        ema_fast = float(sig["ema_fast"])
        ema_slow = float(sig["ema_slow"])
        rsi_val = float(sig["rsi"])
        macd_hist = float(sig["macd_hist"])
        sl = sig.get("stop_loss")
        tp = sig.get("take_profit")

        if sl is None or tp is None:
            if signal_text == "BUY":
                sl = round(price * 0.97, 4)
                tp = round(price * 1.03, 4)
            elif signal_text == "SELL":
                sl = round(price * 1.03, 4)
                tp = round(price * 0.97, 4)
            else:
                sl = round(price * 0.97, 4)
                tp = round(price * 1.03, 4)

        if signal_text == "BUY":
            sig_line = "🟢 BUY"
        elif signal_text == "SELL":
            sig_line = "🔴 SELL"
        else:
            sig_line = "🟡 WAIT"

        trend = "Up" if ema_fast > ema_slow else "Down"
        momentum = "Bullish" if macd_hist > 0 else "Bearish"

        if rsi_val > 70:
            rsi_zone = "High (Overbought)"
        elif rsi_val < 30:
            rsi_zone = "Low (Oversold)"
        else:
            rsi_zone = "Normal"

        if signal_text == "BUY":
            plan_line = "Look for buys while above support."
        elif signal_text == "SELL":
            plan_line = "Look for sells while below resistance."
        else:
            plan_line = "Best to wait. No clear edge."

        msg = (
            f"📊 {symbol} — {timeframe}\n\n"
            f"Signal: {sig_line}\n"
            f"Price: {round(price, 4)}\n\n"
            f"Quick view:\n"
            f"• Trend: {trend}\n"
            f"• Momentum: {momentum}\n"
            f"• RSI: {round(rsi_val, 1)} ({rsi_zone})\n\n"
            f"Plan:\n"
            f"• Stop loss: {sl}\n"
            f"• Take profit: {tp}\n"
            f"• {plan_line}\n\n"
            f"⚠️ Not financial advice. Use your own risk."
        )

        await query.message.reply_text(msg)

    except Exception as e:
        logging.exception("Error in button_handler")
        await query.message.reply_text(f"Error: {e}")


# -----------------------------
#  MAIN
# -----------------------------
def main():
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN is missing in .env")

    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("raw", raw_cmd))
    app.add_handler(CommandHandler("signal", signal_cmd))
    app.add_handler(CommandHandler("panel", panel_cmd))
    app.add_handler(CallbackQueryHandler(button_handler))

    print("🤖 Bot is running in FREE MODE (no OpenAI).")
    app.run_polling()


if __name__ == "__main__":
    main()
