# **TradeBot**

**TradeBot** is a  automation tool designed for trading, equipped with multiple utilities for easy integration with APIs and seamless development workflow.

---

### **Installation**

To set up the required dependencies for the project, simply run the following command:

```bash
pip install -r requirements.txt
```
---

### **How to Run**

- Setup Paytm Money Developer Account
    - First, create a Paytm Money Developer account if you haven’t already.
    - Create an application from the Developer Dashboard.
    - Copy the **API Key** and **API Secret** from the dashboard.

- Create the Credential File

    - In the /config directory, create a credential.json file.
    - Make sure the credential.json contains the same keys as config_example.json, with your API Key and API Secret.
    - Run the Script

To run any Python file, execute the following command from the root directory:
``` bash
python -m <folder/file_name>

```

To run the FastAPI app:
```bash
uvicorn main:app --host 0.0.0.0 --port 8080 --workers 1
```
---

### **Coding Guidelines**

- Creating a Branch
For any development work, create a new branch following the naming convention:
    ``` bash
    TB{X}-<BranchName>
    ```
    Where
    - **X** is the issue/task number (e.g., TB1, TB2, etc.)
    - **<BranchName>** is a brief, descriptive name of the task or feature being worked on.
    **Examples**:
        -   TB1-UpdateReadMe
        -   TB2-BuildingSMAIndicator

- Creating a Commit
Follow this commit message convention to maintain clarity and consistency across the project:

    ``` bash
    TB{X}: <Commit Message>
    ```
    Where 
    - **X** is the task/issue number, and the commit message describes the change or feature added.
    **Examples** 
        - TB1: Update README with installation steps
        - TB2: Implementing the SMA indicator logic
        
- Code Sanity and Formatting
To ensure clean, readable code, we have integrated tools like Black, Flake8,isort and Pre-commit hooks for code formatting and static analysis.

    - Check Formatting
        Before committing your changes, run the following command to verify your code formatting and check for any issues:
```bash
pre-commit run --all-files
```

This will ensure that all the checks pass before you commit your changes. If any issues are found, you’ll be prompted to fix them before committing.
    
###  Indicators
- Volume Osciallator : Uses Simple Moving Average
- Volume Osciallator EMA : Uses Exponential Moving Average
- Simple Moving Average/s
- Triple ExponentialMovingAverage
- Support Band
- Resistant Band


### Strategy
- BollingerBands
- BollingerBandsWithVolumeOscillator 
- GAINX
- SMAs
- RSI + MACD Confluence
- SuperTrend
- Ichimoku Cloud
- VWAP + RSI
- Multi-Indicator Confluence (12 Indicators)
- Donchian Breakout (Turtle Trading)
- Mean Reversion (CCI+Stoch+WilliamsR)
- Smart Money Volume Flow
- Trend Rider (SAR+ADX+Keltner)
- Fibonacci Swing Trading
- Pivot Point Intraday

### Deployment to Cluster

``` bash
 helm install tradebot-release ./tradebot-chart
```

In Local, LoadBalancer will not work.

---

## Live Monitor — Real-Time Telegram Alerts

The live monitor runs on an **Oracle Free Tier VM** and sends instant Telegram notifications when any of the 13 strategies generate buy/sell signals during market hours.

### Features
- Scans ~190 stocks every 5 minutes during market hours (9:15 AM – 3:30 PM IST)
- Runs all 13 strategies in parallel
- Sends instant Telegram notifications with confluence detection
- Mock portfolio (paper trading) with risk management (SL/TP/trailing stop)
- Interactive Telegram commands (`/mockbuy`, `/mocksell`, `/portfolio`, etc.)
- Auto-sleeps outside market hours, auto-restarts on crash

### Prerequisites
- An [Oracle Cloud Free Tier](https://www.oracle.com/cloud/free/) account (Always Free VM)
- A Telegram account

### Step 1: Create a Telegram Bot

1. Open Telegram → search **@BotFather** → send `/newbot`
2. Pick a name and username for your bot
3. Copy the **bot token** (looks like `7123456789:AAF1234...`)
4. Message your bot (send "hello"), then open:
   ```
   https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates
   ```
5. Find `"chat":{"id":123456789}` → copy the **chat ID**

### Step 2: Create an Oracle Free VM

1. Sign up at [Oracle Cloud](https://www.oracle.com/cloud/free/)
2. Create a **VM.Standard.E2.1.Micro** instance (Always Free, 1 OCPU, 1 GB RAM)
3. Choose **Ubuntu 22.04** as the OS image
4. Download the SSH key during creation

### Step 3: Deploy to the VM

```bash
# Copy project to VM
scp -i your_key.pem -r ./tradebot ubuntu@<VM_PUBLIC_IP>:~/tradebot

# SSH into the VM
ssh -i your_key.pem ubuntu@<VM_PUBLIC_IP>

# Run the setup script
cd ~/tradebot
chmod +x setup_vm.sh
./setup_vm.sh
```

### Step 4: Configure Credentials

```bash
nano ~/tradebot/.env
```

Fill in your Telegram credentials:
```ini
TELEGRAM_BOT_TOKEN=7123456789:AAF1234567890abcdef
TELEGRAM_CHAT_ID=123456789
SCAN_INTERVAL=5
```

### Step 5: Start the Service

```bash
# Start
sudo systemctl start tradebot-live

# Check status
sudo systemctl status tradebot-live

# View logs
tail -f ~/tradebot/logs/live_monitor.log

# Stop
sudo systemctl stop tradebot-live
```

The service auto-starts on boot and auto-restarts on crash.

### Step 6: Test on Telegram

Message your bot with `/start` — you should see:

> 🤖 **TradeBot Live Monitor**
> Market: 🟢 OPEN
> Monitoring: 190 stocks
> Scan Interval: 5 min

### Telegram Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Status overview |
| `/help` | All commands |
| `/status` | Market & monitor status |
| `/portfolio` | Mock portfolio with live P&L |
| `/positions` | List open positions |
| `/history` | Trade history with win rate |
| `/mockbuy STOCK.NS [price] [qty]` | Paper-buy a stock |
| `/mocksell STOCK.NS [price]` | Paper-sell a stock |
| `/watchlist` | View monitored stocks |
| `/scan` | Force immediate scan |
| `/reset` | Reset mock portfolio |

**Examples:**
```
/mockbuy RELIANCE.NS              → Buy at latest price, auto qty
/mockbuy RELIANCE.NS 2500 10      → Buy 10 shares at ₹2500
/mocksell RELIANCE.NS              → Sell at latest price
/portfolio                         → See all positions + P&L
```

### Architecture

```
┌─────────────────────────────────────────────┐
│         Oracle Free VM (always-on)          │
│                                             │
│   live_monitor.py                           │
│   ├── Scan Loop (every 5 min)              │
│   │   ├── yfinance batch fetch             │
│   │   ├── 13 strategies in parallel        │
│   │   ├── Signal → Telegram notification   │
│   │   └── Risk check on held positions     │
│   │                                         │
│   ├── Telegram Polling (always active)     │
│   │   └── /mockbuy /mocksell /portfolio    │
│   │                                         │
│   └── Mock Portfolio (JSON persistence)    │
│       ├── Position tracking + SL/TP        │
│       └── Trade history + win rate         │
└─────────────────────────────────────────────┘
```

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Bot not responding | Verify `TELEGRAM_BOT_TOKEN` in `.env` |
| No signals | Market may be closed; try `/scan` to force |
| Service won't start | Run `journalctl -u tradebot-live -n 50` |
| Out of memory | Set `SCAN_INTERVAL=10` or use `MONITOR_STOCKS` to reduce stock count |
| yfinance rate limit | Increase `SCAN_INTERVAL` to 10-15 minutes |


### BackTest:

```
python -m backtest.run_all_backtests 2>&1 | Out-String
```

