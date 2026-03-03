#!/bin/bash
# ============================================================
# TradeBot Live Monitor — Oracle VM Setup Script
# Run this on your Oracle Free Tier VM (Ubuntu/Oracle Linux)
# ============================================================

set -e

echo "=== TradeBot Live Monitor Setup ==="
echo ""

# --- 1. System dependencies ---
echo "[1/6] Installing system dependencies..."
sudo apt-get update -y
sudo apt-get install -y python3 python3-pip python3-venv git

# --- 2. Clone/copy project ---
echo "[2/6] Setting up project directory..."
PROJECT_DIR="/home/$(whoami)/tradebot"
if [ ! -d "$PROJECT_DIR" ]; then
    echo "Please copy the tradebot project to $PROJECT_DIR first."
    echo "Example: scp -r ./tradebot user@your-vm-ip:~/tradebot"
    exit 1
fi
cd "$PROJECT_DIR"

# --- 3. Python virtual environment ---
echo "[3/6] Setting up Python virtual environment..."
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# --- 4. Create directories ---
echo "[4/6] Creating directories..."
mkdir -p logs data

# --- 5. Configure environment ---
echo "[5/6] Configuring environment..."
ENV_FILE="$PROJECT_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
    cat > "$ENV_FILE" << 'EOF'
# TradeBot Live Monitor Configuration
# Fill in your values below

# Telegram Bot (required)
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here

# Scan interval in minutes (default: 5)
SCAN_INTERVAL=5

# Optional: Override stock list (comma-separated)
# MONITOR_STOCKS=RELIANCE.NS,TCS.NS,INFY.NS
EOF
    echo ""
    echo "  ⚠️  Edit $ENV_FILE with your Telegram credentials!"
    echo "  See SETUP_TELEGRAM.md for instructions."
    echo ""
fi

# --- 6. Install systemd service ---
echo "[6/6] Installing systemd service..."

# Load env vars into service file
SERVICE_FILE="/etc/systemd/system/tradebot-live.service"
PYTHON_PATH="$PROJECT_DIR/venv/bin/python"
USER=$(whoami)

sudo tee "$SERVICE_FILE" > /dev/null << SVCEOF
[Unit]
Description=TradeBot Live Market Monitor
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$PROJECT_DIR
ExecStart=$PYTHON_PATH live_monitor.py
EnvironmentFile=$PROJECT_DIR/.env

Restart=always
RestartSec=30

StandardOutput=append:$PROJECT_DIR/logs/live_monitor.log
StandardError=append:$PROJECT_DIR/logs/live_monitor_error.log

MemoryMax=512M
CPUQuota=80%

[Install]
WantedBy=multi-user.target
SVCEOF

sudo systemctl daemon-reload
sudo systemctl enable tradebot-live.service

echo ""
echo "=== Setup Complete! ==="
echo ""
echo "Next steps:"
echo "  1. Edit ~/.env with Telegram credentials (see SETUP_TELEGRAM.md)"
echo "  2. Start the service:"
echo "     sudo systemctl start tradebot-live"
echo "  3. Check status:"
echo "     sudo systemctl status tradebot-live"
echo "  4. View logs:"
echo "     tail -f $PROJECT_DIR/logs/live_monitor.log"
echo "  5. Message your bot on Telegram with /start"
echo ""
