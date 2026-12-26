import email
from email.header import decode_header
import imaplib
import os
import time
import urllib.parse
import urllib.request

IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
IMAP_USER = os.getenv("IMAP_USER", "")
IMAP_PASS = os.getenv("IMAP_PASS", "")
ALLOWED_DOMAIN = os.getenv("ALLOWED_DOMAIN", "").lower()
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
CHAT_ID = os.getenv("CHAT_ID", "")


def decode_str(value):
  if not value:
    return ""
  parts = decode_header(value)
  out = []
  for part, enc in parts:
    if isinstance(part, bytes):
      out.append(part.decode(enc or "utf-8", errors="replace"))
    else:
      out.append(part)
  return "".join(out)


def send_telegram(text):
  url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
  data = urllib.parse.urlencode(
      {"chat_id": CHAT_ID, "text": text[:3900]}
  ).encode()
  req = urllib.request.Request(url, data=data)
  with urllib.request.urlopen(req, timeout=20) as resp:
    resp.read()


def get_body(msg):
  if msg.is_multipart():
    for part in msg.walk():
      ctype = part.get_content_type()
      disp = str(part.get("Content-Disposition") or "")
      if ctype == "text/plain" and "attachment" not in disp:
        payload = part.get_payload(decode=True)
        if payload:
          charset = part.get_content_charset() or "utf-8"
          return payload.decode(charset, errors="replace")
  else:
    payload = msg.get_payload(decode=True)
    if payload:
      charset = msg.get_content_charset() or "utf-8"
      return payload.decode(charset, errors="replace")
  return ""


def check_mail():
  mail = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
  mail.login(IMAP_USER, IMAP_PASS)
  mail.select("INBOX")

  status, data = mail.search(None, "UNSEEN")
  if status != "OK":
    mail.logout()
    return

  for msg_id in data[0].split():
    status, msg_data = mail.fetch(msg_id, "(RFC822)")
    if status != "OK":
      continue
    msg = email.message_from_bytes(msg_data[0][1])

    to_addr = decode_str(msg.get("To", "")).lower()
    delivered_to = decode_str(msg.get("Delivered-To", "")).lower()
    if ALLOWED_DOMAIN not in to_addr and ALLOWED_DOMAIN not in delivered_to:
      continue

    from_addr = decode_str(msg.get("From", ""))
    subject = decode_str(msg.get("Subject", "(بدون عنوان)"))
    body = get_body(msg).strip()

    text = (
        f"📩 رسالة جديدة على {ALLOWED_DOMAIN}\n"
        f"إلى: {to_addr or delivered_to}\n"
        f"من: {from_addr}\n"
        f"الموضوع: {subject}\n\n"
        f"{body[:1500]}"
    )
    send_telegram(text)

  mail.logout()


if __name__ == "__main__":
  print("Bot started watching IMAP...", flush=True)
  while True:
    try:
      check_mail()
    except Exception as e:
      print("Error:", e, flush=True)
    time.sleep(15)
