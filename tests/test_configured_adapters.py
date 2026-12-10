"""Every restaurant in both configs must reach its adapter.

A missing import in main.py only shows up when that adapter runs, which for
Praha's menubot restaurants meant four broken cards in the daily email
(2026-09-10) while every unit test stayed green. These tests walk the real
configs and check each entry gets as far as making a request.
"""
import unittest
from datetime import date
from unittest.mock import Mock, patch

import main
from scrapers.menicka import fetch_menicka_menu
from scrapers.prague import StaleMenuError


class ConfiguredAdaptersTest(unittest.TestCase):
    SENTINEL = "adapter reached the network"

    def _errors_for(self, path: str) -> list[tuple[str, str]]:
        restaurants = main.load_restaurants(path)
        self.assertTrue(restaurants, f"{path} has no restaurants")
        # Every adapter shares the one requests module, so stubbing it here
        # keeps the walk offline whichever way an adapter imported its helpers.
        with patch("requests.get", side_effect=RuntimeError(self.SENTINEL)):
            results = main.scrape_all(restaurants)
        return [(r["name"], r["error"] or "") for r in results]

    def _assert_every_adapter_resolves(self, path: str) -> None:
        for name, error in self._errors_for(path):
            with self.subTest(restaurant=name):
                self.assertIn(
                    self.SENTINEL,
                    error,
                    f"{name} never got as far as fetching its menu: {error}",
                )

    def test_praha_restaurants_reach_their_adapter(self) -> None:
        self._assert_every_adapter_resolves("config/praha.yaml")

    def test_kolin_restaurants_reach_their_adapter(self) -> None:
        self._assert_every_adapter_resolves("config/kolin.yaml")


class MenickaMenuTest(unittest.TestCase):
    URL = "https://www.menicka.cz/api/iframe/?id=3801"
    TODAY = date(2026, 12, 10)
    WIDGET = """
        <div class="content"><h2>Středa 9.12.2026</h2>
            <table class="menu"><tr><td class="food">Včerejší jídlo</td></tr></table>
        </div>
        <div class="content"><h2>Čtvrtek 10. 12. 2026 <span>dnes</span></h2>
            <table class="menu">
                <tr class="info"><td class="food">Nápoj zdarma</td></tr>
                <tr class="soup photomenu">
                    <td class="food" colspan="2">Bramboračka</td><td class="prize">50 Kč</td>
                </tr>
                <tr class="main photomenu">
                    <td class="no">1.</td><td class="food">Pečené kuře</td>
                    <td class="prize">169 Kč</td>
                </tr>
            </table>
        </div>
        <div class="content"><h2>Pátek 11.12.2026</h2>
            <table class="menu"><tr class="soup">
                <td class="food" colspan="2">Pro tento den nebylo zadáno menu.</td>
            </tr></table>
        </div>
    """

    def test_selects_only_todays_dishes_and_prices(self) -> None:
        with patch("requests.get", return_value=Mock(text=self.WIDGET)):
            menu = fetch_menicka_menu(self.URL, today=self.TODAY)

        self.assertEqual(menu.heading, "Čtvrtek 10.12.2026")
        self.assertEqual(
            [(item.name, item.price) for item in menu.items],
            [("Bramboračka", "50 Kč"), ("Pečené kuře", "169 Kč")],
        )

    def test_marks_unpublished_day_as_stale(self) -> None:
        with patch("requests.get", return_value=Mock(text=self.WIDGET)):
            for day in (date(2026, 12, 11), date(2026, 12, 14)):
                with self.subTest(day=day), self.assertRaises(StaleMenuError):
                    fetch_menicka_menu(self.URL, today=day)

    def test_unrecognized_widget_is_a_parser_error(self) -> None:
        with patch("requests.get", return_value=Mock(text="<h2>Menu</h2>")):
            with self.assertRaisesRegex(ValueError, "No dated menu"):
                fetch_menicka_menu(self.URL, today=self.TODAY)


if __name__ == "__main__":
    unittest.main()
