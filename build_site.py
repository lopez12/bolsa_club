import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import market

ROOT = Path(__file__).resolve().parent
SUBMISSIONS = ROOT / "submissions"
HISTORY = ROOT / "data" / "history.json"
SITE = ROOT / "_site"


def now():
    return dt.datetime.now(dt.timezone.utc)


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise market.CompetitionError(f"No se pudo leer {path.name}: {exc}") from exc


def upload_time(path):
    result = subprocess.run(
        ["git", "log", "--diff-filter=A", "--format=%cI", "-1", "HEAD", "--", path.relative_to(ROOT).as_posix()],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    if result.returncode or not result.stdout.strip():
        raise market.CompetitionError(f"{path.name} debe estar agregado a un commit antes de procesarlo.")
    return result.stdout.strip()


def load_submissions(history):
    submitted = {}
    for path in SUBMISSIONS.glob("*.json"):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        data = load_json(path)
        if not isinstance(data, dict) or set(data) != {"version", "participant", "kind", "allocations"} or type(data["version"]) is not int or data["version"] != 1:
            raise market.CompetitionError(f"{path.name}: formato inválido.")
        name, kind = data["participant"], data["kind"]
        if not isinstance(name, str) or name not in market.PARTICIPANTS or kind not in ("initial", "rebalance"):
            raise market.CompetitionError(f"{path.name}: participante o tipo inválido.")
        expected = f"{name}-{kind}.json"
        if path.name != expected:
            raise market.CompetitionError(f"El archivo debe llamarse {expected}, no {path.name}.")
        allocations = market.validate_allocations(name, data["allocations"])
        submitted[path.name] = (name, kind, allocations, digest, path)
    for filename, digest in history["processed"].items():
        if filename not in submitted or submitted[filename][3] != digest:
            raise market.CompetitionError(f"{filename} ya fue procesado y no debe modificarse ni eliminarse.")
    pending = []
    for filename, (name, kind, allocations, digest, path) in submitted.items():
        if filename not in history["processed"]:
            pending.append((upload_time(path), filename, name, kind, allocations, digest))
    return sorted(pending, key=lambda item: (dt.datetime.fromisoformat(item[0]), item[2], item[3] != "initial"))


def apply_submission(history, name, kind, allocations, digest, filename, submitted_at, quotes, timestamp):
    snapshots = history["snapshots"]
    existing = snapshots.get(name, [])
    benchmark = snapshots.get(market.BENCHMARK, [])
    if benchmark and timestamp >= dt.datetime.fromisoformat(benchmark[0]["created_at"]) + market.YEAR:
        raise market.CompetitionError("La competencia de un año ya terminó.")
    if kind == "initial" and existing:
        raise market.CompetitionError(f"{name} ya tiene una asignación inicial.")
    if kind == "rebalance" and (len(existing) != 1 or existing[0]["kind"] != "initial"):
        raise market.CompetitionError(f"{name} necesita una asignación inicial y solo puede rebalancear una vez.")
    if not benchmark:
        if kind != "initial":
            raise market.CompetitionError("La competencia debe comenzar con una asignación inicial.")
        snapshots[market.BENCHMARK] = [make_snapshot("benchmark", market.BUDGET, {"VOO": 10000}, quotes, timestamp, submitted_at)]
    total = market.value_positions(existing[-1]["total"], existing[-1]["positions"], quotes) if existing else market.BUDGET
    snapshots.setdefault(name, []).append(make_snapshot(kind, total, allocations, quotes, timestamp, submitted_at))
    history["processed"][filename] = digest


def make_snapshot(kind, total, allocations, quotes, timestamp, submitted_at):
    return {
        "kind": kind, "total": total, "created_at": timestamp.isoformat(), "submitted_at": submitted_at,
        "positions": {ticker: {"basis_points": points, "entry_price": quotes[ticker]["price"], "price_at": quotes[ticker]["at"]} for ticker, points in allocations.items()},
    }


def create_public_state(history, quotes, errors, timestamp):
    snapshots = history["snapshots"]
    benchmark = snapshots.get(market.BENCHMARK, [])
    end = dt.datetime.fromisoformat(benchmark[0]["created_at"]) + market.YEAR if benchmark else None
    entries = []
    for name in [*market.PARTICIPANTS, market.BENCHMARK]:
        stocks = market.PARTICIPANTS.get(name, [("VOO", "Vanguard S&P 500 ETF", "Benchmark")])
        available = snapshots.get(name, [])
        entry = {"name": name, "benchmark": name == market.BENCHMARK, "pending": not available, "stocks": [], "rebalance_at": None}
        if available:
            snapshot = available[-1]
            entry["started_at"] = available[0]["created_at"]
            entry["rebalance_at"] = snapshot["created_at"] if snapshot["kind"] == "rebalance" else None
            for ticker, company, category in stocks:
                position = snapshot["positions"][ticker]
                quote = quotes.get(ticker)
                entry["stocks"].append({
                    "ticker": ticker, "company": company, "category": category,
                    "allocation": position["basis_points"] / 100, "amount": snapshot["total"] * position["basis_points"] / 10000,
                    "entry_price": position["entry_price"], "entry_at": position["price_at"],
                    "price": quote["price"] if quote else None, "price_at": quote["at"] if quote else None,
                    "currency": "MXN" if ticker.endswith(".MX") else "USD",
                    "return_pct": (quote["price"] / position["entry_price"] - 1) * 100 if quote else None,
                })
            if all(stock["price"] is not None for stock in entry["stocks"]):
                entry["value"] = market.value_positions(snapshot["total"], snapshot["positions"], quotes)
                entry["return_pct"] = (entry["value"] / market.BUDGET - 1) * 100
        else:
            entry["stocks"] = [{"ticker": t, "company": c, "category": cat} for t, c, cat in stocks]
        entries.append(entry)
    return {"entries": entries, "started_at": benchmark[0]["created_at"] if benchmark else None,
            "ends_at": end.isoformat() if end else None, "ended": bool(end and timestamp >= end),
            "quote_error": " ".join(errors) if errors else None, "updated_at": timestamp.isoformat()}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def build():
    history = load_json(HISTORY)
    if not isinstance(history, dict) or set(history) != {"version", "processed", "snapshots"} or history["version"] != 1:
        raise market.CompetitionError("El historial no tiene el formato esperado.")
    pending = load_submissions(history)
    for submitted_at, filename, name, kind, allocations, digest in pending:
        tickers = list(allocations)
        if not history["snapshots"].get(market.BENCHMARK):
            tickers.append("VOO")
        quotes = market.get_quotes(tickers)
        apply_submission(history, name, kind, allocations, digest, filename, submitted_at, quotes, now())
    timestamp = now()
    benchmark = history["snapshots"].get(market.BENCHMARK, [])
    end = dt.datetime.fromisoformat(benchmark[0]["created_at"]) + market.YEAR if benchmark else None
    cutoff = end if end and timestamp >= end else None
    tickers = [ticker for snapshots in history["snapshots"].values() for ticker in snapshots[-1]["positions"]]
    quotes, errors = market.get_quotes(tickers, cutoff=cutoff, partial=True)
    state = create_public_state(history, quotes, errors, timestamp)
    if pending:
        write_json(HISTORY, history)
    SITE.mkdir(exist_ok=True)
    for filename in ("index.html", "style.css", "app.js"):
        shutil.copy2(ROOT / filename, SITE / filename)
    write_json(SITE / "data" / "state.json", state)
    print(f"Solicitudes procesadas: {len(pending)}. Actualización: {timestamp.isoformat()}.")
    if errors:
        print("Aviso de cotizaciones: " + " ".join(errors), file=sys.stderr)


if __name__ == "__main__":
    try:
        build()
    except (market.CompetitionError, OSError, KeyError, TypeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
