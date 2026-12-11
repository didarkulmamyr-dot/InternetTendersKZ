
import requests
import json
import re
import time
from pathlib import Path
from bs4 import BeautifulSoup
from config import MIN_TENDER_AMOUNT

BASE_URL = "https://old.goszakup.gov.kz"
SEARCH_URL = BASE_URL + "/ru/search/lots"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
}

session = requests.Session()
session.headers.update(HEADERS)


def load_words(filename):
    path = Path(filename)
    if not path.exists():
        return []
    return [
        line.strip().lower()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


KEYWORDS = load_words("keywords.txt")
EXCLUDES = load_words("exclude_keywords.txt")


def normalize(text):
    return re.sub(r"\s+", " ", text.lower()).strip()


def contains_keyword(text):
    text = normalize(text)
    return any(word in text for word in KEYWORDS)


def contains_exclusion(text):
    text = normalize(text)
    return any(word in text for word in EXCLUDES)


def parse_amount(value):
    if not value:
        return None

    value = value.replace("\xa0", "").replace(" ", "")
    value = value.replace(",", ".")

    match = re.search(r"\d+(?:\.\d+)?", value)

    if not match:
        return None

    try:
        return float(match.group())
    except ValueError:
        return None


def get_column(headers, variants):
    for i, header in enumerate(headers):
        if any(word in normalize(header) for word in variants):
            return i
    return None


def search_keyword(keyword):
    results = []

    params = {
        "filter[name]": keyword,
        "filter[more]": "5"
    }

    try:
        response = session.get(
            SEARCH_URL,
            params=params,
            timeout=40
        )
        response.raise_for_status()

        if "captcha" in response.text.lower():
            print("Обнаружена проверка CAPTCHA")
            return results

        soup = BeautifulSoup(response.text, "html.parser")

        for table in soup.find_all("table"):
            rows = table.find_all("tr")

            if len(rows) < 2:
                continue

            headers = [
                cell.get_text(" ", strip=True)
                for cell in rows[0].find_all(["th", "td"])
            ]

            amount_col = get_column(
                headers,
                ["плановая сумма", "сумма закупки", "сумма лота", "сумма"]
            )

            title_col = get_column(
                headers,
                ["наименование", "название"]
            )

            lot_col = get_column(
                headers,
                ["номер лота"]
            )

            status_col = get_column(
                headers,
                ["статус"]
            )

            customer_col = get_column(
                headers,
                ["заказчик", "организатор"]
            )

            for row in rows[1:]:
                cells = row.find_all(["td", "th"])

                if not cells:
                    continue

                link = row.find(
                    "a",
                    href=re.compile(r"/ru/announce/index/")
                )

                if not link:
                    continue

                href = link.get("href", "")
                id_match = re.search(r"/index/(\d+)", href)

                if not id_match:
                    continue

                announcement_id = id_match.group(1)

                def cell_value(index):
                    if index is None or index >= len(cells):
                        return ""
                    return cells[index].get_text(" ", strip=True)

                title = cell_value(title_col) or link.get_text(
                    " ", strip=True
                )

                amount_text = cell_value(amount_col)
                amount = parse_amount(amount_text)

                status = cell_value(status_col)
                lot_number = cell_value(lot_col)
                customer = cell_value(customer_col)

                full_text = normalize(
                    row.get_text(" ", strip=True)
                )

                if not contains_keyword(full_text):
                    continue

                if contains_exclusion(full_text):
                    continue

                if "опубликован" not in normalize(status):
                    continue

                if amount is None or amount < MIN_TENDER_AMOUNT:
                    continue

                results.append({
                    "announcement_id": announcement_id,
                    "lot_number": lot_number,
                    "title": title,
                    "customer": customer,
                    "amount": amount,
                    "status": status,
                    "url": BASE_URL + href
                })

        return results

    except requests.RequestException as error:
        print(f"Ошибка поиска '{keyword}': {error}")
        return results


def main():
    all_tenders = {}

    print("Начинаем поиск интернет-тендеров")
    print(f"Ключевых слов: {len(KEYWORDS)}")
    print(f"Минимальная сумма: {MIN_TENDER_AMOUNT} тенге")

    for keyword in KEYWORDS:
        print(f"Поиск: {keyword}")

        tenders = search_keyword(keyword)

        for tender in tenders:
            key = (
                tender["announcement_id"]
                + "_"
                + tender["lot_number"]
            )

            all_tenders[key] = tender

        time.sleep(1)

    data = {
        "tenders": list(all_tenders.values())
    }

    with open("tenders.json", "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    print(f"Найдено подходящих лотов: {len(all_tenders)}")

    return data


if __name__ == "__main__":
    main()
