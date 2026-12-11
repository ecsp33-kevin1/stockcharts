"""Daily NAV comparison for the stockcharts repo — MoneyDJ scraper version.

Yesterday's conclusion was "no clean free REST API for fund NAV".
That is still true for a JSON API — but MoneyDJ's NAV tables ARE
fetchable with a plain GET, with a date range in the URL, and parse
cleanly as HTML tables. No key, no login, no POST / VIEWSTATE.

URLs (verified 2026-12-11, data through 2026-12-10):
- Nomura Small Cap (ACIC08):
  https://tbb.moneydj.com/w/wr/wr02_ACIC08-0119_0_2021-01-01_2026-12-10.djhtm
- Allianz Taiwan Tech (ACDD04):
  https://tbb.moneydj.com/w/wr/wr02_ACDD04-6506_0_2014-10-23_2026-12-10.djhtm

Caveats, stated plainly in the code:
- This is screen-scraping a third-party page, not an official API.
  MoneyDJ could change the URL pattern or block it; treat it as a
  working prototype, not a guaranteed feed. CubeLV MCP (get_funds /
  fundNavs, fundSearch by ISIN) remains the cleaner long-term route —
  its fund code for domestic funds is the fund's tax ID, not the ISIN,
  so fundSearch must be used first to resolve ISIN -> code.
- The two funds are accumulation-type with no distributions, so
  comparing indexed NAV is the same as comparing total return here.

Usage: python3 fund_nav_daily.py
  -- fetches both series (or reuses the CSVs already in fund_data/),
     writes fund_nav_daily.html (indexed chart, base 100 = 2021-01-04)
     and prints the key returns.
  CSVs are kept in fund_data/ (not data/, which is gitignored).
"""
import csv
import re
import urllib.request
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BASE = Path(__file__).parent

FUNDS = {
    "野村中小基金": {
        "isin": "TW000T3207Y5",
        "wmf": "WMF000034",
        "url": "https://tbb.moneydj.com/w/wr/wr02_ACIC08-0119_0_2021-01-01_2026-12-10.djhtm",
        "csv": BASE / "fund_data" / "nomura_nav.csv",
    },
    "安聯台灣科技基金": {
        "isin": "TW000T3604Y3",
        "wmf": "WMF001876",
        "url": "https://tbb.moneydj.com/w/wr/wr02_ACDD04-6506_0_2014-10-23_2026-12-10.djhtm",
        "csv": BASE / "fund_data" / "allianz_nav.csv",
    },
}

COLOURS = {"野村中小基金": "#1f77b4", "安聯台灣科技基金": "#d62728"}


def fetch_nav(url: str) -> pd.DataFrame:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    rows = re.findall(r"(\d{4}/\d{2}/\d{2})\s*</td>\s*<td[^>]*>\s*([\d,\.]+)", html)
    seen = {}
    for d, v in rows:
        seen[d] = float(v.replace(",", ""))
    df = pd.DataFrame(sorted(seen.items()), columns=["date", "nav"])
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def load_or_fetch(name: str, meta: dict) -> pd.DataFrame:
    try:
        df = fetch_nav(meta["url"])
        meta["csv"].parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(meta["csv"], index=False, date_format="%Y/%m/%d")
        print(f"{name}: fetched {len(df)} rows, {df['date'].min().date()} to {df['date'].max().date()}")
        return df
    except Exception as e:  # noqa: BLE001 - fall back to the saved CSV
        print(f"{name}: fetch failed ({e}), using saved {meta['csv'].name}")
        df = pd.read_csv(meta["csv"], parse_dates=["date"])
        return df.sort_values("date").reset_index(drop=True)


def get_fund_frame(name: str) -> pd.DataFrame:
    """Drop-in shape for etf_performance.py: Date / Close (NAV) / Volume."""
    df = load_or_fetch(name, FUNDS[name])
    out = df.rename(columns={"date": "Date", "nav": "Close"})
    out["Volume"] = 0
    return out[["Date", "Close", "Volume"]]


def main() -> None:
    frames = {name: get_fund_frame(name) for name in FUNDS}
    # Common window: Nomura series starts 2021-01-04
    merged = frames["野村中小基金"].merge(
        frames["安聯台灣科技基金"], on="Date", suffixes=("_nomura", "_allianz")
    )
    for col in ("Close_nomura", "Close_allianz"):
        merged[col.replace("Close_", "idx_")] = merged[col] / merged[col].iloc[0] * 100

    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=(
            "每日淨值歸一化比較 (2021-01-04 = 100) — MoneyDJ 淨值表，截至 2026/12/10",
            "近況放大：2026/09/30 = 100 — 10 月高點後大跌、11/20 低點後反彈",
        ),
        vertical_spacing=0.16,
    )
    for name, col, colour in [
        ("野村中小基金", "idx_nomura", COLOURS["野村中小基金"]),
        ("安聯台灣科技基金", "idx_allianz", COLOURS["安聯台灣科技基金"]),
    ]:
        fig.add_trace(
            go.Scatter(x=merged["Date"], y=merged[col], name=name,
                       line=dict(color=colour, width=2)),
            row=1, col=1,
        )
    recent = merged[merged["Date"] >= "2026-09-30"].copy()
    for name, col, colour in [
        ("野村中小基金", "Close_nomura", COLOURS["野村中小基金"]),
        ("安聯台灣科技基金", "Close_allianz", COLOURS["安聯台灣科技基金"]),
    ]:
        recent[col.replace("Close_", "ridx_")] = recent[col] / recent[col].iloc[0] * 100
        fig.add_trace(
            go.Scatter(x=recent["Date"], y=recent[col.replace("Close_", "ridx_")],
                       name=name + " (近況)", line=dict(color=colour, width=2),
                       showlegend=False),
            row=2, col=1,
        )
    fig.update_layout(title="野村中小基金 vs 安聯台灣科技基金 — 每日淨值版", height=780)
    fig.update_yaxes(title_text="歸一化淨值", row=1, col=1)
    fig.update_yaxes(title_text="歸一化淨值 (9/30=100)", row=2, col=1)
    out = BASE / "fund_nav_daily.html"
    fig.write_html(str(out), include_plotlyjs="cdn")
    print(f"Wrote {out}")

    last = merged.iloc[-1]
    first = merged.iloc[0]
    print(f"2021-01-04 -> 2026-12-10: 野村 {last['Close_nomura']/first['Close_nomura']-1:+.1%}, "
          f"安聯 {last['Close_allianz']/first['Close_allianz']-1:+.1%}")
    print(f"2026/12/10 淨值: 野村 {last['Close_nomura']:.2f}, 安聯 {last['Close_allianz']:.2f}")


if __name__ == "__main__":
    main()
