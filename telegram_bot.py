"""
Telegram Bot Integration for TradeBot.
Sends real-time buy/sell notifications and supports interactive commands
for mock portfolio management.

Setup:
  1. Message @BotFather on Telegram
  2. Create a new bot with /newbot
  3. Copy the bot token
  4. Set env vars: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
  5. To get chat ID: message your bot, then visit
     https://api.telegram.org/bot<TOKEN>/getUpdates
"""

import asyncio
import os
import re
from typing import Optional

import aiohttp

from utils.queueLogger import logger

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
TELEGRAM_API_BASE = "https://api.telegram.org/bot{token}"


class TelegramBot:
    """Async Telegram bot for sending notifications and handling commands."""

    def __init__(self, token: str = None, chat_id: str = None):
        self.token = token or TELEGRAM_BOT_TOKEN
        self.chat_id = chat_id or TELEGRAM_CHAT_ID
        self.base_url = TELEGRAM_API_BASE.format(token=self.token)
        self._session: Optional[aiohttp.ClientSession] = None
        self._last_update_id = 0
        self._command_handlers = {}

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    # === Sending Messages ===

    async def send_message(
        self, text: str, chat_id: str = None, parse_mode: str = "HTML"
    ) -> bool:
        """Send a text message to a Telegram chat."""
        cid = chat_id or self.chat_id
        if not self.token or not cid:
            logger.warning("Telegram bot token or chat_id not configured")
            return False

        url = f"{self.base_url}/sendMessage"
        # Telegram has a 4096 char limit per message; split if needed
        chunks = self._split_message(text, 4000)

        session = await self._get_session()
        for chunk in chunks:
            payload = {
                "chat_id": cid,
                "text": chunk,
                "parse_mode": parse_mode,
                "disable_web_page_preview": True,
            }
            try:
                async with session.post(url, json=payload) as resp:
                    data = await resp.json()
                    if not data.get("ok"):
                        logger.error(f"Telegram API error: {data}")
                        # Retry without parse_mode in case of formatting issues
                        payload["parse_mode"] = ""
                        async with session.post(url, json=payload) as retry_resp:
                            retry_data = await retry_resp.json()
                            if not retry_data.get("ok"):
                                logger.error(f"Telegram retry error: {retry_data}")
                                return False
            except Exception as e:
                logger.error(f"Error sending Telegram message: {e}")
                return False

        return True

    async def send_signal_notification(
        self,
        action: str,
        stock: str,
        price: float,
        strategy: str,
        recommendation: str = "",
        confluence_count: int = 0,
    ) -> bool:
        """Send a formatted buy/sell signal notification."""
        if action == "BUY":
            emoji = "🟢"
            header = "BUY SIGNAL"
        else:
            emoji = "🔴"
            header = "SELL SIGNAL"

        confidence = ""
        if confluence_count >= 3:
            confidence = "🔥🔥🔥 VERY HIGH CONFIDENCE"
        elif confluence_count >= 2:
            confidence = "🔥🔥 HIGH CONFIDENCE"
        elif confluence_count == 1:
            confidence = "🔥 MODERATE"

        msg = (
            f"{emoji} <b>{header}</b> {emoji}\n"
            f"━━━━━━━━━━━━━━━━━━━\n"
            f"<b>Stock:</b> {stock}\n"
            f"<b>Price:</b> ₹{price:.2f}\n"
            f"<b>Strategy:</b> {strategy}\n"
        )

        if confidence:
            msg += f"<b>Confidence:</b> {confidence}\n"

        if recommendation:
            msg += f"\n📋 {recommendation}\n"

        msg += (
            f"\n━━━━━━━━━━━━━━━━━━━\n"
            f"💡 Reply /mockbuy {stock} to add to mock portfolio\n"
            f"💡 Reply /mocksell {stock} to exit position"
        )

        return await self.send_message(msg)

    async def send_exit_alert(
        self, stock: str, current_price: float, buy_price: float, reason: str
    ) -> bool:
        """Send an exit/stop-loss alert for a held position."""
        pnl = current_price - buy_price
        pnl_pct = (pnl / buy_price) * 100 if buy_price else 0
        emoji = "📈" if pnl >= 0 else "📉"

        msg = (
            f"⚠️ <b>EXIT ALERT</b> ⚠️\n"
            f"━━━━━━━━━━━━━━━━━━━\n"
            f"<b>Stock:</b> {stock}\n"
            f"<b>Reason:</b> {reason}\n"
            f"<b>Buy:</b> ₹{buy_price:.2f} → <b>Now:</b> ₹{current_price:.2f}\n"
            f"{emoji} <b>P&L:</b> ₹{pnl:.2f} ({pnl_pct:+.2f}%)\n"
            f"\n💡 Reply /mocksell {stock} to close position"
        )

        return await self.send_message(msg)

    async def send_portfolio_update(self, summary: str) -> bool:
        """Send portfolio summary."""
        # Convert plain text to HTML-safe
        safe = summary.replace("<", "&lt;").replace(">", "&gt;")
        return await self.send_message(f"<pre>{safe}</pre>")

    async def send_market_status(self, status: str) -> bool:
        """Send market open/close status."""
        return await self.send_message(f"📢 {status}")

    async def send_scan_summary(
        self,
        total_stocks: int,
        buy_signals: int,
        sell_signals: int,
        scan_time: float,
        cycle: int,
    ) -> bool:
        """Send a brief scan cycle summary (only if signals found)."""
        if buy_signals == 0 and sell_signals == 0:
            return True  # Don't spam when no signals

        msg = (
            f"📊 <b>Scan Cycle #{cycle}</b>\n"
            f"Stocks: {total_stocks} | "
            f"🟢 Buy: {buy_signals} | 🔴 Sell: {sell_signals}\n"
            f"⏱ {scan_time:.1f}s"
        )
        return await self.send_message(msg)

    # === Receiving Commands (Polling) ===

    def register_command(self, command: str, handler):
        """Register a command handler. Handler signature: async handler(args: str, chat_id: str)"""
        self._command_handlers[command.lower().strip("/")] = handler

    async def poll_updates(self) -> list:
        """Long-poll for new messages/commands."""
        url = f"{self.base_url}/getUpdates"
        params = {
            "offset": self._last_update_id + 1,
            "timeout": 10,
            "allowed_updates": '["message"]',
        }

        try:
            session = await self._get_session()
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                data = await resp.json()
                if not data.get("ok"):
                    return []

                updates = data.get("result", [])
                for update in updates:
                    self._last_update_id = max(
                        self._last_update_id, update["update_id"]
                    )
                return updates
        except asyncio.TimeoutError:
            return []
        except Exception as e:
            logger.error(f"Error polling Telegram updates: {e}")
            return []

    async def process_updates(self, updates: list):
        """Process incoming updates and dispatch to command handlers."""
        for update in updates:
            message = update.get("message", {})
            text = message.get("text", "").strip()
            chat_id = str(message.get("chat", {}).get("id", ""))

            if not text or not chat_id:
                continue

            # Restrict access to authorized chat ID only
            if self.chat_id and chat_id != self.chat_id:
                logger.warning(f"Unauthorized access from chat_id: {chat_id}")
                await self.send_message(
                    "⛔ Unauthorized. This bot is private.", chat_id=chat_id, parse_mode=""
                )
                continue

            # Parse command
            if text.startswith("/"):
                parts = text.split(maxsplit=1)
                command = parts[0].lower().strip("/").split("@")[0]  # Remove bot name
                args = parts[1] if len(parts) > 1 else ""

                handler = self._command_handlers.get(command)
                if handler:
                    try:
                        await handler(args, chat_id)
                    except Exception as e:
                        logger.error(f"Error handling command /{command}: {e}")
                        await self.send_message(
                            f"❌ Error: {str(e)}", chat_id=chat_id, parse_mode=""
                        )
                else:
                    await self.send_message(
                        "Unknown command. Try /help", chat_id=chat_id, parse_mode=""
                    )

    async def start_polling_loop(self):
        """Run the polling loop (call this in your async event loop)."""
        logger.info("Telegram bot polling started")
        while True:
            try:
                updates = await self.poll_updates()
                if updates:
                    await self.process_updates(updates)
            except Exception as e:
                logger.error(f"Polling loop error: {e}")
                await asyncio.sleep(5)

    # === Utilities ===

    @staticmethod
    def _split_message(text: str, max_len: int = 4000) -> list:
        """Split long messages into chunks."""
        if len(text) <= max_len:
            return [text]
        chunks = []
        while text:
            if len(text) <= max_len:
                chunks.append(text)
                break
            # Find a good split point
            split_at = text.rfind("\n", 0, max_len)
            if split_at == -1:
                split_at = max_len
            chunks.append(text[:split_at])
            text = text[split_at:].lstrip("\n")
        return chunks

    async def verify_connection(self) -> bool:
        """Verify the bot token and connection work."""
        if not self.token:
            return False
        url = f"{self.base_url}/getMe"
        try:
            session = await self._get_session()
            async with session.get(url) as resp:
                data = await resp.json()
                if data.get("ok"):
                    bot_info = data["result"]
                    logger.info(
                        f"Telegram bot connected: @{bot_info.get('username', 'unknown')}"
                    )
                    return True
                return False
        except Exception as e:
            logger.error(f"Telegram connection error: {e}")
            return False
