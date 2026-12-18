import concurrent.futures
import datetime as dt
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal, InvalidOperation

BUDGET = 100_000.0
YEAR = dt.timedelta(days=365)
PARTICIPANTS = {
    "Sari": [("XOM", "ExxonMobil", "Dividendos"), ("T", "AT&T", "Dividendos"), ("MSFT", "Microsoft", "Gigantes"), ("WMT", "Walmart", "Gigantes"), ("NVO", "Novo Nordisk", "Castigadas"), ("ADBE", "Adobe", "Castigadas"), ("FEMSAUBD.MX", "FEMSA", "México"), ("CEMEXCPO.MX", "Cemex", "México")],
    "Arturo": [("CVX", "Chevron", "Dividendos"), ("KO", "Coca-Cola", "Dividendos"), ("NFLX", "Netflix", "Gigantes"), ("AAPL", "Apple", "Gigantes"), ("COIN", "Coinbase", "Castigadas"), ("BA", "Boeing", "Castigadas"), ("GCARSOA1.MX", "Grupo Carso", "México"), ("BIMBOA.MX", "Bimbo", "México")],
    "Diego": [("PFE", "Pfizer", "Dividendos"), ("KHC", "Kraft Heinz", "Dividendos"), ("NVDA", "Nvidia", "Gigantes"), ("GOOGL", "Google", "Gigantes"), ("LULU", "Lululemon", "Castigadas"), ("LVS", "Las Vegas Sands", "Castigadas"), ("ASURB.MX", "ASUR", "México"), ("HERDEZ.MX", "Herdez", "México")],
    "Beto": [("UPS", "UPS", "Dividendos"), ("JNJ", "Johnson & Johnson", "Dividendos"), ("AVGO", "Broadcom", "Gigantes"), ("AMZN", "Amazon", "Gigantes"), ("NOW", "ServiceNow", "Castigadas"), ("ORCL", "Oracle", "Castigadas"), ("GMEXICOB.MX", "Grupo México", "México"), ("AMXB.MX", "América Móvil", "México")],
}
BENCHMARK = "S&P 500"


class CompetitionError(Exception):
    pass


def validate_allocations(name, allocations):
    if name not in PARTICIPANTS or not isinstance(allocations, dict) or set(allocations) != {stock[0] for stock in PARTICIPANTS[name]}:
        raise CompetitionError("La asignación debe incluir exactamente las 8 acciones del participante.")
    result = {}
    for ticker, value in allocations.items():
        try:
            percentage = Decimal(str(value))
            points = percentage * 100
            if not percentage.is_finite() or points != points.to_integral_value() or not 500 <= points <= 3000:
                raise ValueError()
            result[ticker] = int(points)
        except (InvalidOperation, ValueError, TypeError):
            raise CompetitionError("Cada porcentaje debe estar entre 5% y 30%, con máximo dos decimales.")
    if sum(result.values()) != 10_000:
        raise CompetitionError("La suma de las asignaciones debe ser exactamente 100%.")
    return result


def yahoo_quote(ticker, cutoff=None):
    params = {"interval": "1d"}
    if cutoff:
        cutoff = cutoff.replace(hour=0, minute=0, second=0, microsecond=0)
        params.update(period1=int((cutoff - dt.timedelta(days=14)).timestamp()), period2=int(cutoff.timestamp()))
    else:
        params["range"] = "5d"
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(ticker) + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 portfolio-league/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            data = json.load(response)["chart"]["result"][0]
        currency = data["meta"]["currency"]
        if currency != ("MXN" if ticker.endswith(".MX") else "USD"):
            raise ValueError(f"moneda inesperada: {currency}")
        candles = [(timestamp, price) for timestamp, price in zip(data["timestamp"], data["indicators"]["quote"][0]["close"]) if price is not None and math.isfinite(price) and price > 0 and (not cutoff or timestamp < cutoff.timestamp())]
        if not candles:
            raise ValueError("sin precios de cierre")
        timestamp, price = candles[-1]
        if not cutoff:
            timestamp = data["meta"].get("regularMarketTime", timestamp)
        return {"price": price, "at": dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).isoformat(), "currency": currency}
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise CompetitionError(f"No se pudo obtener un precio válido para {ticker}: {exc}") from exc


def get_quotes(tickers, cutoff=None, partial=False):
    results, errors = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(yahoo_quote, ticker, cutoff): ticker for ticker in set(tickers)}
        for future in concurrent.futures.as_completed(futures):
            ticker = futures[future]
            try:
                results[ticker] = future.result()
            except CompetitionError as exc:
                if not partial:
                    raise
                errors.append(str(exc))
    return (results, errors) if partial else results


def value_positions(total, positions, quotes):
    return sum(total * position["basis_points"] / 10_000 * quotes[ticker]["price"] / position["entry_price"] for ticker, position in positions.items())
