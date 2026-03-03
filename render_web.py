"""
Render.com Web Service wrapper for Live Monitor.
Runs a minimal health-check HTTP server alongside the live monitor.
This allows deployment on Render's free Web Service tier.
"""

import asyncio
import os
import threading

from dotenv import load_dotenv

load_dotenv()

from aiohttp import web

from live_monitor import LiveMonitor


async def health_handler(request):
    """Health check endpoint for Render."""
    return web.json_response({
        "status": "ok",
        "service": "tradebot-live-monitor",
    })


async def start_web_server():
    """Start a minimal web server for Render's health checks."""
    app = web.Application()
    app.router.add_get("/", health_handler)
    app.router.add_get("/health", health_handler)

    port = int(os.getenv("PORT", "10000"))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"Health server running on port {port}")


async def main():
    """Run both the web server and live monitor concurrently."""
    monitor = LiveMonitor()

    await asyncio.gather(
        start_web_server(),
        monitor.run(),
    )


if __name__ == "__main__":
    asyncio.run(main())
