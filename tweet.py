import datetime
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import tweepy  # For Twitter integration

from companies.final import companies
from data.datafetchers import ConfigurableStockData
from strategy.bbwithvolosc import BollingerBandsWithVolOsc
from strategy.gainx import GainX

# === Signal Configuration ===
start_date = datetime.datetime(2024, 1, 1)
end_date = datetime.datetime.today()
volm_thresholds = [2, 5, 9]
gainx = 15
bounce = 2

final_StocksBB = []
final_StocksGainX = []

# === Signal Generation ===
for stock in companies:
    stock_data_bot = ConfigurableStockData(
        stocks=[stock],
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )
    result = stock_data_bot.fetch(file_name="UNIONBANK.NS")

    strategy1 = BollingerBandsWithVolOsc(
        result,
        [stock],
        window=22,
        std_dev=2,
        short_period=5,
        long_period=10,
        volm_thresholds=volm_thresholds,
    )
    strategy2 = GainX(result, gainx, bounce)

    signals1 = strategy1.generate_signals()
    signals2 = strategy2.generate_signals()

    if signals1:
        for action, date, price in signals1:
            if date[1].date() == end_date.date():
                final_StocksBB.append([stock, date])

    if signals2:
        for signal in signals2:
            signal_date = signal["GainBuyDate"]
            if signal_date:
                signal_date = signal_date.strftime("%Y-%m-%d")
                signal_date = datetime.datetime.strptime(signal_date, "%Y-%m-%d").date()
                if signal_date == end_date.date():
                    final_StocksGainX.append([stock, signal["GainBuyDate"]])

# === Compose Signal Summary ===
if not final_StocksBB and not final_StocksGainX:
    body = "No stocks generated for Bollinger Band or GainX"
else:
    body = ""
    if final_StocksBB:
        stock_details_bb = "\n".join(
            [f"{stock} on {date[1].date()}" for stock, date in final_StocksBB]
        )
        body += f"Stocks for Bollinger Band:\n{stock_details_bb}\n"
    else:
        body += "No stocks for Bollinger Band\n"

    if final_StocksGainX:
        stock_details_gainx = "\n".join(
            [f"{stock} on {date}" for stock, date in final_StocksGainX]
        )
        body += f"\nStocks for GainX:\n{stock_details_gainx}"
    else:
        body += "\nNo stocks for GainX"

# === Notification (Email + Twitter) ===
today_date = datetime.datetime.today().strftime("%Y-%m-%d")
subject = f"Today ({today_date}) Stock Signals"

sender_email = os.getenv("EMAIL_ADDRESS")
password = os.getenv("EMAIL_PASSWORD")
receiver_email = os.getenv("RECEIVER_EMAIL")

try:
    # --- Email Sending ---
    if not sender_email or not receiver_email or not subject or not body:
        raise ValueError("Sender email, recipient email, subject, or body cannot be None.")

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = receiver_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(sender_email, password)
        server.sendmail(sender_email, receiver_email, msg.as_string())
        print("Email sent successfully")

    # --- Twitter Posting ---
    twitter_api_key = os.getenv("TWITTER_API_KEY")
    twitter_api_secret = os.getenv("TWITTER_API_SECRET")
    twitter_access_token = os.getenv("TWITTER_ACCESS_TOKEN")
    twitter_access_secret = os.getenv("TWITTER_ACCESS_TOKEN_SECRET")

    if not all([twitter_api_key, twitter_api_secret, twitter_access_token, twitter_access_secret]):
        raise EnvironmentError("Twitter API credentials are missing.")

    auth = tweepy.OAuth1UserHandler(
        twitter_api_key, twitter_api_secret,
        twitter_access_token, twitter_access_secret
    )
    twitter_api = tweepy.API(auth)

    tweet = f"{subject}\n\n{body[:270]}..." if len(body) > 280 else f"{subject}\n\n{body}"
    twitter_api.update_status(tweet)
    print("Tweet sent successfully")

except Exception as e:
    print(f"Notification failed: {e}")
