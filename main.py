import asyncio
import logging
import pandas as pd
import numpy as np
import ccxt.async_support as ccxt
from telegram import Bot, Update
import platform
import json
from datetime import datetime, timedelta, timezone
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import CallbackContext
from telegram.ext import MessageHandler, filters


# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler()],
)

if platform.system() == "Windows":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Telegram bot token and chat ID
TELEGRAM_TOKEN = "7992435639:AAFUju5EEL2vvykI4UGOWQR8LPE5nMlFndI"

CHAT_ID = "1151193863"


def load_binance_config():
    with open('config.json', 'r') as f:
        config = json.load(f)
    return config['binance']

binance_config = load_binance_config()

# Specify the testnet URL for the Spot market or Futures market
exchange = ccxt.binance({
    'apiKey': binance_config['api_key'],
    'secret': binance_config['api_secret'],
    'enableRateLimit': True,
    'options': {'defaultType': 'spot'}  # for spot trading
})
  # Enable testnet/sandbox mode
exchange.set_sandbox_mode(False)
# Initialize Telegram bot
bot = Bot(token=TELEGRAM_TOKEN)

def load_config():
    with open('config.json', 'r') as f:
        return json.load(f)

# Global variables to track the state of each symbol
checked_symbols_state = {}
bullish = {}
is_running = False
active_trade = None
exit_state = None

config = load_config()
params = config.get("parameters", {})

atr_period = params.get("atr", 10)
multiplier = params.get("multiplier", 3)
ema_period1 = params.get("ema1", 200)
ema_period2 = params.get("ema2", 365)
take_profit_pct = params.get("tp", 0.5)
stop_loss_pct = params.get("sl", 2)
exit_minutes = params.get("exitmin", 20)

def init_from_config():
    global atr_period, multiplier, ema_period1, ema_period2, take_profit_pct, stop_loss_pct, exit_minutes

    config = load_config()
    params = config.get("parameters", {})

    atr_period = params.get("atr", 10)
    multiplier = params.get("multiplier", 3)
    ema_period1 = params.get("ema1", 200)
    ema_period2 = params.get("ema2", 365)
    take_profit_pct = params.get("tp", 0.5)
    stop_loss_pct = params.get("sl", 2)
    exit_minutes = params.get("exitmin", 20)


# Function to fetch the selected coins from config
def get_selected_coins():
    config = load_config()
    return config.get("selected_coins", [])

def save_config(config):
    with open('config.json', 'w') as f:
        json.dump(config, f, indent=4)

async def handle_updates(context: CallbackContext):
    last_update_id = None  # Keeps track of the last processed update ID

    while True:
        try:
            # Fetch new updates, only after the last processed update ID
            updates = await bot.get_updates(limit=1, offset=last_update_id)

            if updates and len(updates) > 0:
                # Process the first (and only) update from the list
                update = updates[0]
                if update.message:
                    await handle_message(update, context)  # Handle the update

                # Update the last processed update ID
                last_update_id = update.update_id + 1

            await asyncio.sleep(10)  

        except Exception as e:
            logging.error(f"Error in handle_updates: {e}")
            await asyncio.sleep(1) 

# Handle start and stop commands
async def handle_message(update: Update, context: CallbackContext):
    if update.message and update.message.chat and update.message.chat.id == int(CHAT_ID):
        if update.message.text == "/start":
            await start_bot(update)
        elif update.message.text == "/stop":
            await stop_bot(update)
        elif update.message.text == "/balance":
            await send_balance(update)
        elif update.message.text == "/status":
            status_message = "Bot is currently running." if is_running else "Bot is currently stopped."
            if active_trade:
                status_message += f"\nActive trade: {active_trade}"
            else:
                status_message += "\nNo active trades."
            await update.message.reply_text(status_message)
        elif update.message.text == "/showconfig":
            config = load_config()
            param_config = config.get('parameters', {})
            config_message = json.dumps(param_config, indent=4)
            await update.message.reply_text(f"Current param config:\n\n{config_message}")
        elif update.message.text and update.message.text.startswith("/set"):
            await set_param(update)
        elif update.message.text == "/help":
            await send_help(update)
        else:
            await update.message.reply_text("தேவையற்ற பதிவு! சகோ, நீங்கள் இவ்வாறு செய்வது என் வேலையை  கடினம் ஆக்குகிறது")
    else:
        logging.warning(f"Unauthorized access attempt from chat ID: {update.message.chat.id}")

async def start_bot(update: Update):
    global is_running
    is_running = True  # Set to True to start the bot
    init_from_config()  
    await update.message.reply_text("Bot has been started fresh and is running now!")
    logging.info("Bot started fresh.")

# Stop the bot
async def stop_bot(update: Update):
    global is_running, active_trade
    is_running = False  # Stop new trades
    logging.info("🚫 Stopping the bot...")

    usdt_balance = await get_balance('USDT')  # Get the current USDT balance
    total_profit_loss = 0.0
    start_balance = float(config.get("start_balance", usdt_balance))  # Initial balance at start

    if active_trade:
        balance = await exchange.fetch_balance()
        trade_symbol = active_trade.split('/')[0]
        amount = balance['free'].get(trade_symbol, 0.0)

        # ✅ Close active trade
        order = await place_market_buy_order(active_trade, amount)  # Convert to USDT
        if order and 'price' in order:
            exit_price = order['price']
            logging.info(f"📉 Active trade closed at {exit_price}.")
        else:
            logging.warning("⚠️ Trade close failed, balance may not be converted fully.")

        active_trade = None  # Reset active trade state

    # ✅ Calculate profit/loss percentage
    profit_loss_pct = ((usdt_balance - start_balance) / start_balance) * 100 if start_balance > 0 else 0.0

    # ✅ Send final bot stop message
    stop_message = f"""
🚫 Bot Stopped: Trading Session Ended  
   - 💰 Profit/Loss: {profit_loss_pct:+.2f}%  
💰 Final Balance: {usdt_balance:.2f} USDT  
📅 Date: {datetime.now().strftime("%Y-%m-%d")}  
⏰ Time: {get_current_ist_time()} IST | {get_current_utc_time()} UTC  
"""
    await send_signal(stop_message)
    logging.info(f"✅ Bot stopped. Final Balance: {usdt_balance:.2f} USDT")

    # ✅ Reset all global states
    await reset_global_states()

    # ✅ Properly close Binance API session before stopping
    await exchange.close()

    logging.info("🚫 Bot fully stopped. Restart manually to resume.")
    return  # Prevents asyncio errors instead of using exit(0)

# Handle the /balance command
async def send_balance(update: Update):
    try:
        # Get the balance from the exchange
        balance = await exchange.fetch_balance()
        
        # Prepare the balance message (showing balance for USDT as an example)
        usdt_balance = balance['free'].get('USDT', 0.0)
        message = f"Your current balance is:\n\n💰 USDT: {usdt_balance:.2f}"

        # If there is an active trade, fetch the balance of the traded symbol
        if active_trade:
            trade_symbol = active_trade.split('/')[0]
            trade_balance = balance['free'].get(trade_symbol, 0.0)
            message += f"\n💰 {trade_symbol}: {trade_balance:.2f}"

        # Send the balance to the user via Telegram
        await bot.send_message(chat_id=update.message.chat.id, text=message)
        logging.info(f"Balance sent to {update.message.chat.id}.")
    except Exception as e:
        logging.error(f"Error fetching balance: {e}")
        await bot.send_message(chat_id=update.message.chat.id, text="Sorry, I couldn't fetch your balance at the moment.")

async def set_param(update: Update):
    try:
        args = update.message.text.split()[1:]
        if args and len(args) == 2:
            param, value = args[0], args[1]
            config = load_config()
            if param in config['parameters']:
                config['parameters'][param] = type(config['parameters'][param])(value)
                save_config(config)
                await update.message.reply_text(f"{param} updated to {value}.")
            else:
                await update.message.reply_text(f"Parameter {param} not found in config.")
        else:
            await update.message.reply_text("Usage: /set <parameter> <value>")
    except (IndexError, ValueError):
        await update.message.reply_text("Usage: /set <parameter> <value>")

async def send_help(update: Update):
    help_message = """
    Available commands:
    /start - Start the trading bot
    /stop - Stop the trading bot
    /balance - Get the current balance
    /status - Get the current status of the bot
    /showconfig - Show the current configuration
    /set <parameter> <value> - Set a configuration parameter
    /help - Show this help message
    """
    await update.message.reply_text(help_message)

async def reset_global_states():
    global checked_symbols_state, bullish, is_running, active_trade, exit_state
    checked_symbols_state = {}  # Clear the checked symbols state
    bullish = {}  # Reset bullish state
    active_trade = None  # Reset active trade
    is_running = False  # Set the bot to not running
    exit_state = None  # Reset exit state
    logging.info("Global states have been reset.")

def has_active_trade():
    global active_trade
    return active_trade is not None

async def fetch_binance_data(symbol, timeframe, limit=500, max_retries=3, retry_delay=2):
    for attempt in range(max_retries):
        try:
            # Attempt to fetch the OHLCV data
            ohlcv = await exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            
            # Convert the data to a Pandas DataFrame
            df = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
            return df

        except Exception as e:
            logging.error(f"Attempt {attempt + 1} failed for {symbol}: {e}")
            if attempt < max_retries - 1:
                logging.info(f"Retrying {symbol} after {retry_delay} seconds...")
                await asyncio.sleep(retry_delay)

    # If all retries fail, log and return an empty DataFrame
    logging.error(f"All {max_retries} attempts failed for {symbol}. Skipping...")
    return pd.DataFrame()


def EMA(close, length, previous_ema):
    alpha = 2 / (length + 1)
    return (close * alpha) + (previous_ema * (1 - alpha))


def calculate_sma(prices, period):
    return prices.rolling(window=period, min_periods=1).mean()


def calculate_ema_with_sma_smoothing(prices, period, smoothing_period):
    ema = prices.copy()
    initial_sma = calculate_sma(prices, smoothing_period)
    ema[:smoothing_period] = initial_sma[:smoothing_period]
    for i in range(smoothing_period, len(prices)):
        ema.iloc[i] = EMA(prices.iloc[i], period, ema.iloc[i - 1])
    return ema

def Supertrend(df, atr_period, multiplier, ema_period1, ema_period2, smoothing_period=9):
    high = df['high']
    low = df['low']
    close = df['close']
    
    # Calculate ATR
    price_diffs = [high - low, high - close.shift(), close.shift() - low]
    true_range = pd.concat(price_diffs, axis=1)
    true_range = true_range.abs().max(axis=1)
    atr = true_range.ewm(alpha=1 / atr_period, min_periods=atr_period).mean()
    
    # HL2 is the average of high and low prices
    hl2 = (high + low) / 2
    
    # Calculate initial bands
    upperband = hl2 + (multiplier * atr)
    lowerband = hl2 - (multiplier * atr)
    
    final_upperband = upperband.copy()
    final_lowerband = lowerband.copy()
    
    # Initialize Supertrend column
    supertrend = [True] * len(df)
    direction = [1] * len(df)  # 1 for uptrend, -1 for downtrend
    
    for i in range(1, len(df)):
        if close[i] > final_upperband[i - 1]:
            supertrend[i] = True
            direction[i] = 1
        elif close[i] < final_lowerband[i - 1]:
            supertrend[i] = False
            direction[i] = -1
        else:
            supertrend[i] = supertrend[i - 1]
            direction[i] = direction[i - 1]
            
            # Adjust the bands
            if supertrend[i] and final_lowerband[i] < final_lowerband[i - 1]:
                final_lowerband[i] = final_lowerband[i - 1]
            if not supertrend[i] and final_upperband[i] > final_upperband[i - 1]:
                final_upperband[i] = final_upperband[i - 1]

        # Nullify bands according to trend
        if supertrend[i]:
            final_upperband[i] = np.nan
        else:
            final_lowerband[i] = np.nan
    
    # Calculate EMA using the helper method with SMA(9) for smoothing
    df['EMA1'] = calculate_ema_with_sma_smoothing(close, ema_period1, smoothing_period)
    df['EMA2'] = calculate_ema_with_sma_smoothing(close, ema_period2, smoothing_period)
    
    # Create a single Supertrend Value column
    supertrend_value = pd.Series(final_lowerband)
    supertrend_value[~pd.Series(supertrend)] = final_upperband[~pd.Series(supertrend)]
    
    # Add columns to DataFrame
    df['Supertrend'] = supertrend
    df['Supertrend Direction'] = direction
    df['Supertrend Value'] = supertrend_value
    
    return df


# Function to send message to Telegram
async def send_signal(message):
    try:
        await bot.send_message(chat_id=CHAT_ID, text=message)
        logging.info(f"Signal sent: {message}")
    except Exception as e:
        logging.error(f"Error sending signal: {e}")

def get_current_utc_time():
    return datetime.now(timezone.utc).strftime("%H:%M")

def get_current_ist_time():
    # IST is UTC + 5:30
    ist_timezone = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(ist_timezone).strftime("%H:%M")
async def check_bullish(df):
    current_supertrend_value = df['Supertrend Value'].iloc[-2]
    current_ema1 = df['EMA1'].iloc[-2]
    current_ema2 = df['EMA2'].iloc[-2]
    bullish = df['Supertrend'].iloc[-2]

    if current_supertrend_value > current_ema1 and current_supertrend_value > current_ema2 and bullish:
            return True
    return False
    

async def place_market_order(symbol, amount, side="sell"):
    try:
        # Fetch minimum order amount for the symbol
        market = await exchange.load_markets()
        min_amount = market[symbol]['limits']['amount']['min']

        # Ensure order amount meets the minimum requirement
        if amount < min_amount:
            logging.error(f"❌ Trade exit failed for {symbol}: Order amount ({amount}) is below the minimum ({min_amount})")
            return None

        if side == "sell":
            order = await exchange.create_market_sell_order(symbol, amount)
            logging.info(f"✅ Market sell order placed for {symbol}: {order}")
        else:  # Buy order for closing short trades
            order = await exchange.create_market_buy_order(symbol, amount)
            logging.info(f"✅ Market buy order placed for {symbol}: {order}")

        return order

    except Exception as e:
        logging.error(f"❌ Error placing market order for {symbol}: {e}")
        return None


    
async def place_market_sell_order(symbol, amount):
    try:
        # Ensure leverage is set before placing the trade
        await exchange.set_leverage(leverage, symbol)

        # Place a market sell order (short position)
        order = await exchange.create_market_order(symbol, "sell", amount)
        logging.info(f"Market sell order placed: {order}")
        return order
    except Exception as e:
        logging.error(f"Error placing market sell order for {symbol}: {e}")
        return None

async def get_balance(symbol):
    try:
        balance = await exchange.fetch_balance()
        return balance['total'].get(symbol, 0.0)  # Use 'total' for futures balance
    except Exception as e:
        logging.error(f"Error fetching balance for {symbol}: {e}")
        return 0.0


async def check_strategy(df, symbol):
    global active_trade
    global checked_symbols_state
    symbol_state = checked_symbols_state.get(symbol, { 'triggered': False, 'stored_high': None})
    # Get the most recent values (latest candle)
    current_supertrend_value = df['Supertrend Value'].iloc[-2]
    current_ema1 = df['EMA1'].iloc[-2]
    current_ema2 = df['EMA2'].iloc[-2]
    current_high = df['high'].iloc[-2]
    current_close = df['close'].iloc[-2]
    prev_supertrend_value = df['Supertrend Value'].iloc[-3]
    prev_ema1 = df['EMA1'].iloc[-3]
    prev_ema2 = df['EMA2'].iloc[-3]
    bullish = df['Supertrend'].iloc[-2]
    
    if symbol_state['triggered']:
        if current_supertrend_value < current_ema1 or current_supertrend_value < current_ema2 or not bullish:
            symbol_state.update({ 'triggered': False, 'stored_high': None})

    if prev_supertrend_value < prev_ema1 or prev_supertrend_value < prev_ema2:

        if current_supertrend_value > current_ema1 and current_supertrend_value > current_ema2 and bullish:
                
                symbol_state['stored_high'] = current_high
                symbol_state['triggered'] = True

    if symbol_state['triggered'] and current_close > symbol_state['stored_high'] and bullish and not active_trade:
                    active_trade = symbol
                    logging.info(f"Entry signal for coin: {symbol}")
                    symbol_state.update({ 'triggered': False, 'stored_high': None})
                    checked_symbols_state[symbol] = symbol_state
                    usdt_balance = await get_balance('USDT')  # Check balance in USDT
                    amount = (usdt_balance * 0.99) / current_close  # Calculate the amount of the specific coin to buy
                    order = await place_market_order(symbol, amount)  # Place market buy order
                    return order

    checked_symbols_state[symbol] = symbol_state
    return None


async def exitcondition(df):
    global exit_state, atr_period, multiplier, ema_period1, ema_period2
    if exit_state is None:
        exit_state = {'triggered': False, 'stored_low': None}
    
    df = Supertrend(df, atr_period, multiplier, ema_period1, ema_period2)
    current_supertrend_value = df['Supertrend Value'].iloc[-2]
    current_ema1 = df['EMA1'].iloc[-2]
    current_ema2 = df['EMA2'].iloc[-2]
    current_low = df['low'].iloc[-2]
    current_close = df['close'].iloc[-2]
    bullish = df['Supertrend'].iloc[-2]

    if exit_state['triggered']:
        if current_supertrend_value > current_ema1 or current_supertrend_value > current_ema2:
            exit_state.update({'triggered': False, 'stored_low': None})

    if not exit_state['triggered'] and current_supertrend_value < current_ema1 and current_supertrend_value < current_ema2 and not bullish:
        exit_state['stored_low'] = current_low
        exit_state['triggered'] = True

    if exit_state['triggered'] and current_close < exit_state['stored_low'] and not bullish:
        exit_state.update({'triggered': False, 'stored_low': None})
        return True

    return False

async def process_trade(symbol, entry_price):
    global active_trade, take_profit_pct, stop_loss_pct, exit_minutes

    take_profit_price = entry_price * (1 + take_profit_pct / 100)
    stop_loss_price = entry_price * (1 - stop_loss_pct / 100)
    logging.info(f"Trade for {symbol}: Entry at {entry_price}, Take-profit at {take_profit_price}, Stop-loss at {stop_loss_price}")

    trade_start_time = datetime.now(timezone.utc)

    while active_trade and active_trade == symbol:
        try:
            df_1m = await fetch_binance_data(symbol, timeframe="1m")
            if df_1m.empty:
                logging.warning(f"No data for {symbol}. Skipping...")
                return None

            current_price = df_1m['close'].iloc[-1]

            if current_price >= take_profit_price or current_price <= stop_loss_price or await exitcondition(df_1m) or (datetime.now(timezone.utc) - trade_start_time).total_seconds() / 60 > exit_minutes:
                balance = await exchange.fetch_balance()
                trade_symbol = symbol.split('/')[0]
                amount = balance['free'].get(trade_symbol, 0.0)
                order = await place_market_sell_order(symbol, amount)
                usdt_balance = await get_balance('USDT')  # Get the current USDT balance
                reason = "Take-profit" if current_price >= take_profit_price else "Stop-loss" if current_price <= stop_loss_price else "Exit condition" if await exitcondition(df_1m) else f"Trade duration exceeded {exit_minutes} minutes"
                profit_loss_pct = ((current_price - entry_price) / entry_price) * 100
                message = f"{reason} triggered for {symbol}. Trade closed.\nProfit/Loss: {profit_loss_pct:.2f}%\nCurrent USDT Balance: {usdt_balance:.2f} USD"
                await send_signal(message)
                logging.info(f"{reason} triggered for {symbol}. Profit/Loss: {profit_loss_pct:.2f}%. Current USDT Balance: {usdt_balance:.2f}")
                active_trade = None

                return order
            
            await asyncio.sleep(10)

        except Exception as e:
            logging.error(f"Error processing trade for {symbol}: {e}")

    return None

async def process_symbol(symbol):
    try:
        config = load_config()
        global atr_period, multiplier, ema_period1, ema_period2
       
        global bullish
        bullish_state = bullish.get(symbol, { '1h': True, '15m': True}) 
        # now = datetime.now(timezone.utc)
        # if now.minute == 0:
        #     df_1h = await fetch_binance_data(symbol, "1h")
        #     df_1h = Supertrend(df_1h, atr_period, multiplier, ema_period1, ema_period2)
        #     bull_1h = await check_bullish(df_1h)
        #     bullish_state.update({'1h': bull_1h})
        # if now.minute % 15 == 0:
        #     if bullish_state['1h']:
        #         df_15m = await fetch_binance_data(symbol, "15m")
        #         df_15m = Supertrend(df_15m, atr_period, multiplier, ema_period1, ema_period2)
        #         bull_15m = await check_bullish(df_15m)
        #         bullish_state.update({'15m': bull_15m})

        bullish[symbol] = bullish_state

        if bullish_state['1h'] and bullish_state['15m'] and not has_active_trade():
            # Check strategy for 1-minute timeframe and generate a signal
            df_1m = await fetch_binance_data(symbol, "1m")
            df_1m = Supertrend(df_1m, atr_period, multiplier, ema_period1, ema_period2)

            order = await check_strategy(df_1m, symbol)

            if order:
                entry_price = order['price']  # Use the actual order price as the entry price
                message = f"""
                Trade Taken for {symbol}:

                🔔 Signal Type: Buy Signal  
                💰 Entry Price: {entry_price}  
                📊 Order Details:
                    - Order ID: {order['id']}
                    - Order Type: {order['type']}
                    - Order Status: {order['status']}
                    - Amount: {order['amount']}
                    - Filled: {order['filled']}
                    - Remaining: {order['remaining']}
                    - Cost: {order['cost']}
                    - Fee: {order['fee'] if order['fee'] else order['fees']}
                    - Coins Bought: {order['filled']} {symbol.split('/')[0]}

                📈 Timeframe: 1-Min  
                📅 Date: {datetime.now().strftime("%Y-%m-%d")}
                    - IST Time: {get_current_ist_time()}  
                    - UTC Time: {get_current_utc_time()}  
                """
                await send_signal(message)
                order = await process_trade(symbol, entry_price)
                if order:
                    exit_price = order['price']
                    message = f"""
                    Trade Closed for {symbol}:

                    🔔 Signal Type: Exit Signal  
                    💰 Exit Price: {exit_price}  
                    📊 Order Details:
                        - Order ID: {order['id']}
                        - Order Type: {order['type']}
                        - Order Status: {order['status']}
                        - Amount: {order['amount']}
                        - Filled: {order['filled']}
                        - Remaining: {order['remaining']}
                        - Cost: {order['cost']}
                        - Fee: {order['fee'] if order['fee'] else order['fees']} 
                      
                        - IST Time: {get_current_ist_time()}  
                        - UTC Time: {get_current_utc_time()}  
                    """
                    await send_signal(message)
                    await post_trade_cleanup(symbol)

    except Exception as e:
        logging.error(f"Error processing {symbol}: {e}")

async def post_trade_cleanup(symbol):
    global checked_symbols_state, bullish, active_trade

    # Reset the checked symbols state for all symbols
    checked_symbols_state = {key: {'triggered': False, 'stored_high': None} for key in checked_symbols_state}

    # Reset the bullish state for the symbol that just completed the trade
    # bullish[symbol] = {'1h': False, '15m': False}

    # Clear the active trade
    active_trade = None

    logging.info(f"Post-trade cleanup completed for {symbol}.")

async def wait_for_next_candle():
    """
    Waits until the next 1-minute candle close.
    """
    now = datetime.now(timezone.utc)
    # Calculate the next minute (round up to the next full minute)
    next_candle_time = now.replace(second=0, microsecond=0) + timedelta(minutes=1)

    # Calculate the wait time in seconds
    wait_time = (next_candle_time - now).total_seconds()
    print(f"Waiting {wait_time + 1:.2f} seconds until the next 1-minute candle close at {next_candle_time}...")
    await asyncio.sleep(wait_time + 1)

async def main_loop():
    try:
        selected_coins = get_selected_coins()
  # Limit the number of concurrent tasks
        while True:
            if is_running:  # Only run if the bot is active
                await wait_for_next_candle()
                tasks = [process_symbol(symbol) for symbol in selected_coins]
                await asyncio.gather(*tasks)  # Gather the tasks to run concurrently
            else:
                await asyncio.sleep(5)  # If bot is not running, sleep for a while
    except Exception as e:
        logging.error(f"Unexpected error in main loop: {e}")
    finally:
        await exchange.close()

 


async def start():
    try:
        # Start both the update handling and trading logic concurrently
        task_updates = asyncio.create_task(handle_updates(CallbackContext(bot)))  # Handling updates
        task_trading = asyncio.create_task(main_loop())       # Running the trading logic

        # Await both tasks to run concurrently
        await asyncio.gather(task_updates, task_trading)

    except KeyboardInterrupt:
        logging.info("Bot stopped by user.")
    except Exception as e:
        logging.error(f"Unexpected error in bot loop: {e}")


if __name__ == "__main__":
    try:
        asyncio.run(start())

    except KeyboardInterrupt:
        logging.info("Stopped by user.")
    except Exception as e:
        logging.error(f"Error starting main loop: {e}")
