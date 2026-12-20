"""PDF table helpers for the Microsoft fact sheet. No network access."""
import re
from collections import defaultdict
from decimal import Decimal

SIX = r"((?:\d{1,3}(?:,\d{3})+\s+){5}\d{1,3}(?:,\d{3})+)"


def numeric(text):
    return Decimal(text.replace(",", "").strip())


def positions(page):
    cells = []
    def visit(text, cm, tm, font, size):
        if text.strip():
            x = tm[4]*cm[0] + tm[5]*cm[2] + cm[4]
            y = tm[4]*cm[1] + tm[5]*cm[3] + cm[5]
            cells.append((round(x, 1), round(y, 1), text.strip()))
    page.extract_text(visitor_text=visit)
    return cells


def six_values(text, anchor):
    matches = list(re.finditer(anchor + r"[^\d]{0,90}" + SIX, text, re.I))
    if len(matches) != 1:
        return None
    return [numeric(x) for x in matches[0].group(1).split()]


def microsoft_annual_value(row, texts):
    page = int(row["pdf_page"])
    code = row["metric_code"]
    anchors = {
        "ghg_scope1": r"Scope 1",
        "ghg_scope2_location_based": r"Location-based",
        "ghg_scope2_market_based": r"(?m)^Market-based",
        "ghg_scope3_total": r"Subtotal emissions \(Scope 3\)8",
        "total_energy_consumption": r"Total energy consumption1",
        "electricity_consumption_total": r"Electricity(?=\s+10,)",
        "renewable_electricity_consumption": r"Total matched renewable electricity2",
        "water_withdrawal": r"Total water withdrawals4",
        "water_consumption": r"Total water consumption4",
        "water_discharge": r"Total water discharges4,5",
    }
    if code == "ghg_scope3_category":
        category = re.search(r"Category (\d+)", row["scope_or_category"])
        if not category:
            return None
        # The PDF may wrap the label and footnotes before the six numeric cells.
        pattern = rf"Category {category.group(1)} –"
        found = re.search(pattern + r"(.{0,180}?)" + SIX, texts[page], re.S)
        values = [numeric(x) for x in found.group(2).split()] if found else None
    elif code == "renewable_electricity_share":
        found = re.search(r"Percentage of direct\s+renewable electricity\s*1\s*–\s*–\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", texts[page])
        values = [None, None] + list(map(Decimal, found.groups())) if found else None
    elif code in anchors:
        values = six_values(texts[page], anchors[code])
    else:
        return None
    year = int(row["reporting_period_label"][2:])
    return values[year-2020] if values and 2020 <= year <= 2025 else None


def microsoft_location_values(page):
    cells = positions(page)
    by_y = defaultdict(list)
    for x, y, text in cells:
        by_y[y].append((x, text))
    locations = {}
    for y, items in by_y.items():
        cities = [t for x, t in items if 85 <= x <= 100]
        if not cities:
            continue
        city = " ".join(cities)
        record = {}
        for x, text in items:
            if re.fullmatch(r"[\d,]+", text):
                if 390 <= x <= 460:
                    record["electricity_consumption_data_centres"] = numeric(text)
                elif 535 <= x <= 575:
                    record["water_withdrawal"] = numeric(text)
                elif 890 <= x <= 930:
                    record["water_replenishment"] = numeric(text)
        if record:
            locations[city] = record
    return locations
