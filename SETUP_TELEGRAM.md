# Telegram Bot Setup Guide

## Step 1: Create a Telegram Bot

1. Open Telegram and search for **@BotFather**
2. Send `/newbot`
3. Choose a name (e.g., "TradeBot Alerts")
4. Choose a username (e.g., `your_tradebot_alerts_bot`)
5. **Copy the bot token** — it looks like `7123456789:AAF1234567890abcdef...`

## Step 2: Get Your Chat ID

1. Message your new bot (send anything, like "hello")
2. Open this URL in your browser (replace `YOUR_TOKEN`):
   ```
   https://api.telegram.org/botYOUR_TOKEN/getUpdates
   ```
3. Find `"chat":{"id":123456789}` in the response
4. **Copy the chat ID number** (e.g., `123456789`)

> **Tip for groups:** If you want notifications in a group, add the bot to the group, send a message in the group, then check the getUpdates URL. Group IDs are negative numbers.

## Step 3: Set Environment Variables

### Option A: `.env` file (recommended for VM)
```bash
# In your tradebot directory, edit .env
nano .env
```
```ini
TELEGRAM_BOT_TOKEN=7123456789:AAF1234567890abcdef
TELEGRAM_CHAT_ID=123456789
SCAN_INTERVAL=5
```

### Option B: Export directly (for testing)
```bash
export TELEGRAM_BOT_TOKEN="7123456789:AAF1234567890abcdef"
export TELEGRAM_CHAT_ID="123456789"
```

### Option C: In systemd service (the setup script handles this)
The `setup_vm.sh` script configures the systemd service to read from `.env`.

## Step 4: Test the Connection

```bash
# Quick test — sends a message to your Telegram
python -c "
import asyncio
from telegram_bot import TelegramBot
bot = TelegramBot()
async def test():
    ok = await bot.verify_connection()
    print(f'Connected: {ok}')
    if ok:
        await bot.send_message('🤖 TradeBot test message!')
    await bot.close()
asyncio.run(test())
"
```

## Step 5: Run the Live Monitor

### Locally (for testing):
```bash
export TELEGRAM_BOT_TOKEN="your_token"
export TELEGRAM_CHAT_ID="your_chat_id"
python live_monitor.py
```

### On Oracle VM (as a service):
```bash
# Copy project to VM
scp -r ./tradebot ubuntu@your-vm-ip:~/tradebot

# SSH into VM
ssh ubuntu@your-vm-ip

# Run setup
cd ~/tradebot
chmod +x setup_vm.sh
./setup_vm.sh

# Edit credentials
nano .env

# Start the service
sudo systemctl start tradebot-live
sudo systemctl status tradebot-live

# View logs
tail -f ~/tradebot/logs/live_monitor.log
```

## Bot Commands Reference

Once running, send these commands to your bot on Telegram:

| Command | Description |
|---------|-------------|
| `/start` | Welcome message + status |
| `/help` | List all commands |
| `/status` | Market status + monitor info |
| `/portfolio` | View mock portfolio with P&L |
| `/positions` | List all open positions |
| `/history` | Recent trade history |
| `/mockbuy STOCK.NS [price] [qty]` | Mock buy a stock |
| `/mocksell STOCK.NS [price]` | Mock sell a stock |
| `/watchlist` | View monitored stocks |
| `/scan` | Force immediate scan |
| `/reset` | Reset portfolio to initial capital |

### Mock Buy/Sell Examples

```
/mockbuy RELIANCE.NS              → Buys at latest price, auto quantity
/mockbuy RELIANCE.NS 2500         → Buys at ₹2500, auto quantity
/mockbuy RELIANCE.NS 2500 10      → Buys 10 shares at ₹2500
/mocksell RELIANCE.NS              → Sells at latest price
/mocksell RELIANCE.NS 2600         → Sells at ₹2600
```

## How It Works

```
┌─────────────────────────────────────────────────┐
│            Live Monitor (live_monitor.py)         │
│                                                   │
│  ┌──────────┐   ┌───────────┐   ┌────────────┐  │
│  │ Scan Loop │   │  Telegram  │   │   Mock     │  │
│  │ (5 min)   │   │  Polling   │   │ Portfolio  │  │
│  └─────┬─────┘   └─────┬─────┘   └─────┬──────┘  │
│        │               │               │          │
│  ┌─────▼─────┐   ┌─────▼─────┐   ┌─────▼──────┐  │
│  │  yfinance  │   │ Commands  │   │  JSON File │  │
│  │  Fetch     │   │ /mockbuy  │   │ Persistence│  │
│  └─────┬─────┘   │ /mocksell │   └────────────┘  │
│        │         │ /portfolio│                    │
│  ┌─────▼─────┐   └───────────┘                    │
│  │13 Strategy │                                    │
│  │  Engines   │─── Signals ──► Telegram Notifs    │
│  └───────────┘                                    │
│                                                   │
│  Risk Manager monitors held positions             │
│  └─► Exit alerts (SL/TP/Trailing)                │
└─────────────────────────────────────────────────┘
```

## Oracle Free VM Notes

- **Instance shape**: VM.Standard.E2.1.Micro (1 OCPU, 1 GB RAM) — sufficient
- **OS**: Ubuntu 22.04 (recommended) or Oracle Linux 8
- **Always Free**: The service runs 24/7 for free
- **Memory**: The monitor uses ~200-400 MB during scans
- **Network**: Outbound HTTPS for yfinance + Telegram API (no inbound needed)
- **Tip**: Set `SCAN_INTERVAL=10` if scans are slow on the micro instance

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Bot not responding | Check `TELEGRAM_BOT_TOKEN` is correct |
| No chat ID | Send a message to bot first, then check getUpdates |
| No signals | Market may be closed, or no signals generated today |
| Service won't start | Check `journalctl -u tradebot-live -n 50` |
| Out of memory | Increase `SCAN_INTERVAL` or reduce stock list via `MONITOR_STOCKS` |
| yfinance errors | May be rate-limited; increase scan interval |
