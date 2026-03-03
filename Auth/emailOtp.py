import email
import imaplib
import os
import re

from dotenv import load_dotenv

from constants.constants import GMAIL_IMAP
from utils.queueLogger import logger

load_dotenv()


class OTPFetcher:
    def __init__(self, email_user, email_password):
        self.email_user = email_user
        self.email_password = email_password
        self.mail = None

    def connect(self):
        """Connect to the Gmail IMAP server."""
        try:
            self.mail = imaplib.IMAP4_SSL(GMAIL_IMAP)
            self.mail.login(self.email_user, self.email_password)
        except Exception as e:
            raise ConnectionError(f"Error connecting to the email server: {e}")

    def fetch_latest_email(self, sender, subject):
        """Fetch the latest email from a specific sender with a specific subject."""
        try:
            self.mail.select("inbox")
            status, messages = self.mail.search(
                None, f'(FROM "{sender}" SUBJECT "{subject}")'
            )
            if status != "OK":
                return None
            messages = messages[0].split()
            return messages[-1]  # Get the latest email ID
        except Exception as e:
            raise Exception(f"Error fetching emails: {e}")

    def extract_otp_from_body(self, body):
        """Extract OTP from the email body."""
        otp_match = re.search(r"\d{6}", body)
        if otp_match:
            return otp_match.group(0)
        return None

    def extract_otp_from_subject(self, subject):
        """Extract OTP from the email subject."""
        otp_match = re.search(r"\d{6}", subject)
        if otp_match:
            return otp_match.group(0)
        return None

    def extract_otp(self, msg_data):
        """Extract OTP from the email content (subject and body)."""
        for response_part in msg_data:
            if isinstance(response_part, tuple):
                msg = email.message_from_bytes(response_part[1])

                # Check the subject for OTP
                subject = msg["Subject"]
                otp = self.extract_otp_from_subject(subject)
                if otp:
                    return otp

                # If OTP is not found in the subject, check the body
                if msg.is_multipart():
                    for part in msg.walk():
                        content_type = part.get_content_type()
                        content_disposition = str(part.get("Content-Disposition"))
                        if (
                            content_type == "text/plain"
                            and "attachment" not in content_disposition
                        ):
                            body = part.get_payload(decode=True).decode()
                            otp = self.extract_otp_from_body(body)
                            if otp:
                                return otp
                else:
                    body = msg.get_payload(decode=True).decode()
                    otp = self.extract_otp_from_body(body)
                    if otp:
                        return otp
        return None

    def close_connection(self):
        """Close the email server connection."""
        self.mail.logout()


def get_otp_from_email(email_user, email_password, sender, subject):
    """
    Extracts the OTP from the latest email from the
    specified sender with the given subject.
    Returns the OTP if found, or None if not found.
    """
    otp_fetcher = OTPFetcher(email_user, email_password)

    try:
        # Connect to the email server
        otp_fetcher.connect()

        # Fetch the latest email
        latest_email_id = otp_fetcher.fetch_latest_email(sender, subject)

        if not latest_email_id:
            return None

        # Fetch email content
        status, msg_data = otp_fetcher.mail.fetch(latest_email_id, "(RFC822)")
        logger.info(f"status of email otp fetching: {status}")

        # Extract OTP from the email content
        if status == "OK":
            otp = otp_fetcher.extract_otp(msg_data)
        else:
            otp = 999999

        return otp
    except Exception as e:
        logger.info(f"Error: {e}")
        return None
    finally:
        otp_fetcher.close_connection()


# Example Usage
if __name__ == "__main__":
    # Fetch email credentials from environment variables
    email_user = os.getenv("EMAIL_USER")
    email_password = os.getenv("EMAIL_PASSWORD")
    # https://support.google.com/mail/answer/185833?hl=en

    if not email_user or not email_password:
        logger.info(
            "Email credentials are not set. Please set the environment variables."
        )
        exit(1)

    sender = "alerts@paytmmoney.com"
    subject = "OTP for authorisation"

    otp = get_otp_from_email(email_user, email_password, sender, subject)

    if otp:
        logger.info(f"OTP extracted: {otp}")
    else:
        logger.info("OTP not found.")
