
import os
import json
import requests
import html
from pathlib import Path

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

TENDERS_FILE = "tenders.json"
SENT_FILE = "sent_tenders.json"


def load_sent():
    path = Path(SENT_FILE)

    if not path.exists():
        return []

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def save_sent(sent):
    Path(SENT_FILE).write_text(
        json.dumps(sent, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def send_message(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        json={
            "chat_id": CHAT_ID,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        },
        timeout=30
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(result)

    return True


def format_tender(tender):
    title = html.escape(str(tender.get("title", "Без названия")))
    customer = html.escape(str(tender.get("customer", "Не указан")))
    lot = html.escape(str(tender.get("lot_number", "Не указан")))
    amount = tender.get("amount", 0)
    url = html.escape(str(tender.get("url", "")), quote=True)

    amount_text = f"{amount:,.2f}".replace(",", " ")

    return (
        "🌐 <b>НОВЫЙ ИНТЕРНЕТ-ТЕНДЕР</b>\n\n"
        f"📌 <b>Закупка:</b> {title}\n"
        f"🏢 <b>Заказчик:</b> {customer}\n"
        f"🔢 <b>Номер лота:</b> {lot}\n"
        f"💰 <b>Сумма:</b> {amount_text} ₸\n\n"
        f"🔗 <a href=\"{url}\">Открыть тендер</a>\n\n"
        "━━━━━━━━━━━━━━"
    )


def main():
    if not BOT_TOKEN or not CHAT_ID:
        raise RuntimeError(
            "Не настроены TELEGRAM_BOT_TOKEN или TELEGRAM_CHAT_ID"
        )

    if not Path(TENDERS_FILE).exists():
        print("Файл tenders.json не найден")
        return

    with open(TENDERS_FILE, encoding="utf-8") as file:
        data = json.load(file)

    tenders = data.get("tenders", [])
    sent = set(load_sent())

    new_count = 0

    for tender in tenders:
        key = (
            str(tender.get("announcement_id", ""))
            + "_"
            + str(tender.get("lot_number", ""))
        )

        if not key.strip("_") or key in sent:
            continue

        try:
            message = format_tender(tender)
            send_message(message)

            sent.add(key)
            new_count += 1

            save_sent(list(sent))

            print(f"Отправлен тендер: {key}")

        except Exception as error:
            print(f"Ошибка отправки {key}: {error}")

    print(f"Новых уведомлений отправлено: {new_count}")


if __name__ == "__main__":
    main()
