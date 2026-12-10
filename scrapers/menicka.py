"""Adapter for the dated weekly menu in the Meníčka.cz iframe."""
from __future__ import annotations

from datetime import date

import requests
from bs4 import BeautifulSoup

from .http import with_retries
from .menubot import BROWSER_HEADERS, Menu, MenuItem
from .prague import StaleMenuError, czech_weekday, format_date, parse_czech_date, today_prague


def fetch_menicka_menu(url: str, today: date | None = None, timeout: int = 20) -> Menu:
    today = today_prague(today)
    response = with_retries(lambda: requests.get(url, headers=BROWSER_HEADERS, timeout=timeout), url)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    heading = f"{czech_weekday(today)} {format_date(today)}"

    has_dated_menu = False
    for section in soup.select("div.content"):
        title = section.select_one(":scope > h2")
        published = parse_czech_date(title.get_text(" ", strip=True)) if title else None
        if published is None:
            continue
        has_dated_menu = True
        if published != today:
            continue

        items: list[MenuItem] = []
        for food in section.select(":scope > table.menu tr:not(.info) td.food"):
            name = " ".join(food.get_text(" ", strip=True).split())
            if name == "Pro tento den nebylo zadáno menu.":
                raise StaleMenuError(f"Meníčka.cz has not published the menu for {heading}")
            if name:
                price = food.find_next_sibling("td", class_="prize")
                items.append(MenuItem(name=name, price=price.get_text(" ", strip=True) if price else ""))
        if not items:
            raise ValueError(f"Meníčka.cz menu for {heading} contains no dishes")
        return Menu(heading=heading, items=items)

    if has_dated_menu:
        raise StaleMenuError(f"Meníčka.cz has not published the menu for {heading}")
    raise ValueError("No dated menu found in the Meníčka.cz widget")
