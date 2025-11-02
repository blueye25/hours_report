from __future__ import annotations

import re
from typing import TypedDict


class ParsedReport(TypedDict):
    customer: str
    hours: float | None
    description: str


HEBREW_NUMBER_TO_FLOAT: dict[str, float] = {
    "חצי": 0.5,
    "שעה": 1.0,
    "שעתיים": 2.0,
    "שלוש": 3.0,
    "ארבע": 4.0,
}


def _extract_customer(text: str) -> str:
    # חפש "אצל X Y" או "אצל חברת Z"
    company_match = re.search(r"אצל\s+(חברת\s+\S+)", text)
    if company_match:
        return company_match.group(1)

    person_match = re.search(r"אצל\s+(\S+\s+\S+)", text)
    if person_match:
        return person_match.group(1)

    return "לקוח לא ידוע"


def _extract_hours(text: str) -> float | None:
    # מספרים ספרתיים
    num_match = re.search(r"(\d+(?:[\.,]\d+)?)\s*שעות?", text)
    if num_match:
        return float(num_match.group(1).replace(",", "."))

    # שעה וחצי / שעתיים וחצי
    hour_half = re.search(r"(שעה|שעתיים)\s+וחצי", text)
    if hour_half:
        base = 1.0 if hour_half.group(1) == "שעה" else 2.0
        return base + 0.5

    # מילים בודדות (שעה, שעתיים, שלוש שעות...)
    for word, value in HEBREW_NUMBER_TO_FLOAT.items():
        if re.search(fr"\b{re.escape(word)}\b", text):
            # אם כתוב "שלוש שעות" נחזיר 3.0
            if word in {"שלוש", "ארבע"} and re.search(fr"{word}\s+שעות?", text):
                return value
            if word in {"שעה", "שעתיים", "חצי"}:
                return value if word != "חצי" else 0.5

    return None


def parse_report(text: str) -> ParsedReport:
    customer = _extract_customer(text)
    hours = _extract_hours(text)
    description = text.strip()
    return ParsedReport(customer=customer, hours=hours, description=description)


