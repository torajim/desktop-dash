"""Parser tests against saved sample answers. Run: python -m unittest discover tests"""

from __future__ import annotations

import email.utils
import json
import time
import unittest
from pathlib import Path
from unittest import mock

from desktop_dash import config
from desktop_dash.server import Cache
from desktop_dash.sources import crypto, news, stocks, weather

FIX = Path(__file__).parent / "fixtures"


# The saved feeds are from 12 Dec 2026; pin the clock there so the one-day
# cut-off in news.merge doesn't drop them as the real date moves on.
FIXTURE_NOW = email.utils.parsedate_to_datetime("Sat, 12 Dec 2026 12:40:00 +0900").timestamp()
FIXTURE_CLOCK = mock.patch.object(news.time, "time", return_value=FIXTURE_NOW)


def load(name: str):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class WeatherTest(unittest.TestCase):
    def test_multi_location(self):
        cities = config.DEFAULTS["cities"]
        out = weather.parse(load("openmeteo_multi.json"), cities)
        self.assertEqual([c["name"] for c in out], ["수원", "분당", "서울"])
        self.assertEqual(out[0]["label"], "맑음")
        self.assertEqual(out[1]["icon"], "partly")
        self.assertEqual(out[2]["icon"], "snow")
        self.assertFalse(out[2]["is_day"])
        self.assertEqual(out[0]["high"], 4.0)
        self.assertEqual(out[0]["rain_chance"], 10)

    def test_hourly_starts_at_this_hour(self):
        out = weather.parse(load("openmeteo_multi.json"), config.DEFAULTS["cities"])
        hours = out[0]["hourly"]
        self.assertEqual(len(hours), weather.HOURS)
        self.assertEqual(hours[0]["time"], "2026-12-12T12:00")  # current time is 12:45
        self.assertEqual(hours[0]["hour"], 12)
        rain = [h for h in hours if h["precip"]]
        self.assertEqual([h["hour"] for h in rain], [20, 21])
        self.assertEqual(rain[1]["chance"], 80)
        self.assertEqual(rain[1]["icon"], "rain")
        self.assertEqual(out[1]["hourly"], [])  # no hourly block -> empty list

    def test_daily_week(self):
        out = weather.parse(load("openmeteo_multi.json"), config.DEFAULTS["cities"])
        week = out[0]["daily"]
        self.assertEqual(len(week), 7)
        self.assertEqual(week[0]["date"], "2026-12-12")
        self.assertEqual(out[0]["high"], week[0]["high"])  # today's range stays the first day
        self.assertEqual(week[2]["icon"], "rain")
        self.assertEqual(week[3]["label"], "약한 눈")
        self.assertEqual(week[4]["low"], -9.0)
        self.assertEqual(week[2]["precip"], 6.4)
        self.assertEqual(out[1]["daily"][0]["icon"], "cloudy")  # no code in that day -> fallback

    def test_hourly_late_night_runs_into_tomorrow(self):
        hourly = load("openmeteo_multi.json")[0]["hourly"]
        hours = weather.parse_hourly(hourly, "2026-12-12T23:10", hours=5)
        self.assertEqual([h["time"][8:13] for h in hours], ["12T23", "13T00", "13T01", "13T02", "13T03"])

    def test_single_location_object(self):
        one = load("openmeteo_multi.json")[0]
        out = weather.parse(one, config.DEFAULTS["cities"][:1])
        self.assertEqual(len(out), 1)

    def test_url_has_all_cities(self):
        url = weather.build_url(config.DEFAULTS["cities"])
        self.assertIn("latitude=37.2636%2C37.3827%2C37.5665", url)
        self.assertIn("timezone=Asia%2FSeoul", url)
        self.assertIn("precipitation_probability", url)
        self.assertIn("forecast_days=7", url)
        self.assertIn("weather_code", url.split("daily=")[1].split("&")[0])


class StocksTest(unittest.TestCase):
    def test_naver_rising(self):
        q = stocks.parse_naver(load("naver_rising.json"))
        self.assertEqual(q["price"], 72300)
        self.assertEqual(q["change"], 1200)
        self.assertAlmostEqual(q["change_pct"], 1.69)
        self.assertTrue(q["market_open"])
        self.assertEqual(q["prev_close"], 71100)

    def test_naver_falling(self):
        q = stocks.parse_naver(load("naver_falling.json"))
        self.assertEqual(q["change"], -3000)
        self.assertAlmostEqual(q["change_pct"], -1.63)
        self.assertFalse(q["market_open"])

    def test_yahoo(self):
        y = stocks.parse_yahoo(load("yahoo_chart.json"))
        self.assertEqual(y["series"], [71200.0, 71900.0, 72300.0])
        self.assertEqual(y["price"], 72300.0)
        self.assertAlmostEqual(y["change"], 1200.0)

    def test_falls_back_to_yahoo(self):
        def fake(url):
            if "naver" in url:
                raise OSError("blocked")
            return load("yahoo_chart.json")

        with mock.patch.object(stocks, "fetch_json", side_effect=fake):
            item = stocks.fetch_one({"name": "삼성전자", "code": "005930"})
        self.assertEqual(item["source"], "yahoo")
        self.assertEqual(item["price"], 72300.0)
        self.assertEqual(len(item["series"]), 3)

    def test_uses_naver_price_with_yahoo_line(self):
        def fake(url):
            return load("naver_rising.json") if "naver" in url else load("yahoo_chart.json")

        with mock.patch.object(stocks, "fetch_json", side_effect=fake):
            item = stocks.fetch_one({"name": "삼성전자", "code": "005930"})
        self.assertEqual(item["source"], "naver")
        self.assertEqual(len(item["series"]), 3)

    def test_all_failing_raises(self):
        with mock.patch.object(stocks, "fetch_json", side_effect=OSError("down")):
            with self.assertRaises(RuntimeError):
                stocks.fetch(config.DEFAULTS)


    def test_requests_run_at_the_same_time(self):
        # Two stocks, Naver and Yahoo each: four 0.3s calls should take about 0.3s.
        def slow(url):
            time.sleep(0.3)
            return load("naver_rising.json") if "naver" in url else load("yahoo_chart.json")

        with mock.patch.object(stocks, "fetch_json", side_effect=slow):
            start = time.monotonic()
            out = stocks.fetch(config.DEFAULTS)
            took = time.monotonic() - start
        self.assertEqual([i["code"] for i in out["items"]], ["005930", "000660"])
        self.assertLess(took, 0.9)


class CryptoTest(unittest.TestCase):
    def test_ticker_and_candles(self):
        def fake(url):
            return load("upbit_candles.json") if "candles" in url else load("upbit_ticker.json")

        with mock.patch.object(crypto, "fetch_json", side_effect=fake):
            out = crypto.fetch(config.DEFAULTS)
        item = out["items"][0]
        self.assertEqual(item["name"], "비트코인")
        self.assertEqual(item["price"], 143520000.0)
        self.assertAlmostEqual(item["change_pct"], 1.0704, places=3)
        self.assertEqual(item["series"], [142900000.0, 143100000.0, 143520000.0])


class NewsTest(unittest.TestCase):
    def test_parse_and_merge(self):
        yna = news.parse_feed((FIX / "yonhap.xml").read_bytes(), "연합뉴스")
        goo = news.parse_feed((FIX / "google.xml").read_bytes(), "Google 뉴스")
        self.assertTrue(yna[0]["urgent"])
        self.assertEqual(yna[0]["title"], "한은, 기준금리 연 2.50%로 동결")
        self.assertEqual(yna[1]["title"], "수도권 내일 아침 영하 7도…빙판 주의")
        self.assertEqual(goo[0]["title"], "한은, 기준금리 연 2.50%로 동결")
        self.assertEqual(goo[0]["source"], "한국경제")

        now = email.utils.parsedate_to_datetime("Sat, 12 Dec 2026 12:40:00 +0900").timestamp()
        merged = news.merge([yna, goo], now=now)
        titles = [i["title"] for i in merged]
        self.assertEqual(titles[0], "한은, 기준금리 연 2.50%로 동결")  # urgent first, deduplicated
        self.assertEqual(titles.count("한은, 기준금리 연 2.50%로 동결"), 1)
        self.assertNotIn("오래된 기사", titles)  # older than a day
        self.assertEqual(len(merged), 3)

    def test_urgent_patterns(self):
        for t in ["[속보] a", "【속보】 a", "(긴급) a", "[1보] a", "<2보> a", "속보 a"]:
            self.assertTrue(news.URGENT.match(t), t)
        for t in ["[단독] a", "속보성 기사 정리", "a [속보]"]:
            self.assertFalse(news.URGENT.match(t), t)


    def test_feeds_run_at_the_same_time_and_keep_order(self):
        yonhap = (FIX / "yonhap.xml").read_bytes()
        google = (FIX / "google.xml").read_bytes()

        def slow(url, **kwargs):
            time.sleep(0.3)
            return yonhap if "yna" in url else google

        with mock.patch.object(news, "fetch_bytes", side_effect=slow), FIXTURE_CLOCK:
            start = time.monotonic()
            out = news.fetch(config.DEFAULTS)
            took = time.monotonic() - start
        self.assertTrue(out["items"])
        self.assertLess(took, 0.55)

    def test_one_feed_down_still_returns_the_other(self):
        yonhap = (FIX / "yonhap.xml").read_bytes()

        def half(url, **kwargs):
            if "yna" in url:
                return yonhap
            raise OSError("down")

        with mock.patch.object(news, "fetch_bytes", side_effect=half), FIXTURE_CLOCK:
            out = news.fetch(config.DEFAULTS)
        self.assertTrue(out["items"])


class CacheTest(unittest.TestCase):
    def test_keeps_last_good_data_on_failure(self):
        calls = {"n": 0}

        def flaky(_cfg):
            calls["n"] += 1
            if calls["n"] > 1:
                raise OSError("offline")
            return {"v": 1}

        cfg = {"refresh": {"x": 0}}
        cache = Cache({"x": flaky}, cfg)
        first = cache.get("x")
        self.assertTrue(first["ok"])
        cache.entries["x"]["attempted_at"] = 0  # force a refresh
        second = cache.get("x")
        self.assertTrue(second["stale"])
        self.assertEqual(second["data"], {"v": 1})


class ConfigTest(unittest.TestCase):
    def test_merge_keeps_defaults(self):
        merged = config._merge(config.DEFAULTS, {"refresh": {"stocks": 60}, "port": 9000})
        self.assertEqual(merged["refresh"]["stocks"], 60)
        self.assertEqual(merged["refresh"]["crypto"], 10)
        self.assertEqual(merged["port"], 9000)
        self.assertEqual(config.DEFAULTS["port"], 8765)


if __name__ == "__main__":
    unittest.main()
