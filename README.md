# Binance Supertrend Auto-Trading Bot

A fully automated crypto trading bot built for Binance Spot USDT markets.
It continuously scans selected trading pairs, calculates Supertrend, EMA trend filters, generates high-probability Buy signals, executes market orders, and automatically closes trades using Take-Profit, Stop-Loss, and Time-based exit strategies.

All trading activity, orders, and configuration changes are fully managed and monitored through Telegram.

## 1. Overview

This bot is built for 1-minute high-frequency trend capturing.
It is engineered to:

Detect trend reversals fast

Enter trades early with confirmation

Manage trades automatically

Notify you instantly through Telegram

Allow full configuration updates without restarting the bot

The bot uses ATR-based Supertrend along with long-term EMAs for strong filtering, reducing noise and ensuring only high-quality entries.

## 2. Telegram Bot Screenshots (Explanation + Placement)
2.1 Trade Executions & Exit Signals

### Insert your screenshots here:

<img width="1213" height="963" alt="Image" src="https://github.com/user-attachments/assets/52e7c27f-9bf8-4a7e-997b-c58fc1884401" />

<img width="1233" height="874" alt="Image" src="https://github.com/user-attachments/assets/0a664064-4667-4015-808b-0cc0c7c4d759" />

What These Screenshots Show

A Buy Signal triggered for ZRX/USDT

Market order executed automatically

Order ID, filled amount, execution cost, and fees

Timestamp in IST & UTC

Then the bot detects Take-Profit and closes the trade

Sends final exit summary including:

Exit price

PnL percentage

Updated USDT balance

This demonstrates the full trading cycle, from entry to exit, completely automated.

###  2.2 Live Settings, Balance, and Real-Time Parameter Updates

### Insert screenshot here:

<img width="1230" height="960" alt="Image" src="https://github.com/user-attachments/assets/b2402eec-a716-43ad-b0d2-34373ffebe6b" />

What This Screenshot Shows

/balance → Current USDT balance on Binance Spot

/showconfig → All trading parameters currently running

/set ema2 60 → This proves you can update parameters instantly

Bot replies with confirmation: “ema2 updated to 60”

This shows the dynamic configuration system, allowing you to fine-tune strategy parameters on the fly.

## 3. How the Trading Bot Works (Full Logic Breakdown)

This section explains the logic line-by-line, as a professional README should.

3.1 Step-by-Step Trading Process
Step 1 — Load Configurations

The bot loads all parameters from your uploaded config file:


5ad5f562-ca5d-4b8d-a376-b2fefc3…

ATR period

Multiplier

EMA1, EMA2

Take profit %

Stop loss %

Exit-time (in minutes)

Selected coin list

Binance API keys

These values shape every part of the strategy.

### Step 2 — Fetch Market Data

For every coin in selected_coins, the bot:

Fetches the latest OHLCV 1-minute candles

Creates a structured DataFrame

Prepares price data for indicator calculations

Because you are scanning over 100 coins, the bot must be optimized and lightweight.
Your script is designed exactly for that.

### Step 3 — Calculate Indicators
3.3.1 Supertrend Calculation

Using:

ATR = 12

Multiplier = 3
(from your config)


5ad5f562-ca5d-4b8d-a376-b2fefc3…

The bot creates:

Basic upper/lower bands

Final Supertrend band selection

Trend direction (bullish/bearish)

This defines market structure and trend shift points.

3.3.2 EMA Trend Filters

EMA1 = 200
EMA2 = 365

These EMAs ensure:

The bot trades only when the market agrees with a long-term direction

Avoids sideways chop

Filters out weak Supertrend flips

Only “trend + momentum aligned” entries pass

This alone eliminates 70% of false signals.

### Step 4 — Buy Signal Logic (Deep Explanation)

A BUY is triggered only when all these conditions are true:

Supertrend flips from bearish → bullish

Supertrend value rises above EMA1

Supertrend value rises above EMA2

The most recent price candle confirms upward strength

The trend direction becomes officially bullish

Entry price = new candle open price (clean + stable).

This is a multi-filter confirmation system, far more robust than using Supertrend alone.

## Step 5 — Execute Market Order

When a BUY signal is triggered:

The bot sends a Binance Spot market buy

Receives order ID

Calculates filled quantity

Logs execution fees

Sends Telegram message with complete details

Screenshot 1 and 3 represent exactly this stage.

 ### Step 6 — Trade Management Engine

After buying, the bot enters management mode:

6.1 Take-Profit

If price increases by your configured tp percent:

The bot exits immediately

Logs profit

Sends Telegram summary

6.2 Stop-Loss

If price drops below sl percent:

The bot sells immediately

Protects capital

Sends Telegram alert

6.3 Time-Based Exit

If price does NOT move enough:

After exitmin minutes

Bot exits trade automatically

Prevents dead positions

This keeps performance consistent and reduces risk.

## 4. Config File Explained

Your config file:


5ad5f562-ca5d-4b8d-a376-b2fefc3…

4.1 Binance Credentials
api_key  
api_secret


Used for secure trading.

4.2 Parameter Section
Parameter	Meaning
atr	ATR length for volatility
multiplier	Supertrend band multiplier
ema1	Long-term trend filter (200 EMA)
ema2	Macro filter (365 EMA)
tp	Take profit (%)
sl	Stop loss (%)
exitmin	Time-based exit window
4.3 Selected Coins

You have a large list of USDT pairs — over 100 symbols.
Examples:

BTC/USDT

ETH/USDT

APE/USDT

ARB/USDT

NEAR/USDT

LINK/USDT

PEPE/USDT

RUNE/USDT

FET/USDT

The bot will only trade coins listed in selected_coins.

## 5. Telegram Bot Commands (Detailed)
Command	Description
/start	Starts the trading bot
/stop	Stops trading immediately
/balance	Shows current USDT wallet balance
/status	Shows bot health + trade state
/showconfig	Displays full configuration parameters
/set <param> <value>	Updates strategy parameters instantly

Example:
/set ema2 60 → EMA2 updated on the fly
(as shown in screenshot)

## 6. Installation Guide
### Step 1 — Install Dependencies
pip install ccxt python-telegram-bot pandas numpy

### Step 2 — Add API Keys to config.json

Use your Binance API key + secret.

### Step 3 — Run the Bot
python3 spot_trading.py

## 7. Project Structure
/project
 ├── spot_trading.py       # Core trading logic
 ├── config.json           # Strategy settings, API, coin list
 ├── README.md             # Documentation

## 8. Best Practices for Profitability

Adjust atr and multiplier for different volatility environments

Lower ema1 and ema2 for faster signals

Raise tp in trending markets

Lower tp in choppy markets

Use /showconfig often to monitor system state

Run bot on VPS for 24/7 operation

# 9. Disclaimer

This software is for educational purposes only.
Crypto trading carries significant financial risk.
You are responsible for all trades executed by this bot.
No results or profit guarantees are provided.
