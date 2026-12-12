from . import crypto, news, stocks, weather

FETCHERS = {
    "weather": weather.fetch,
    "stocks": stocks.fetch,
    "crypto": crypto.fetch,
    "news": news.fetch,
}
