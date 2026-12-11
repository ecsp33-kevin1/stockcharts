## Installation
- uv sync

## Execution
- uv run python etf_performance.py
- uv run python fund_nav_daily.py

`fund_nav_daily.py` 比較野村中小基金（WMF000034 / TW000T3207Y5）與安聯台灣科技基金（WMF001876 / TW000T3604Y3）的每日淨值，資料來源是 MoneyDJ 淨值表（網頁表格抓取，非官方 API，MoneyDJ 改版可能失效），淨值資料在 `fund_data/`，執行後會產生 `fund_nav_daily.html`。

`etf_performance.py` 也可把基金納入 ETF 比較：`fetch_and_draw(stock_ids, fund_ids)` 的 `fund_ids` 對應 `fund_data/<name>_nav.csv`（例如 `nomura`、`allianz`），基金淨值會與 ETF 收盤價一起歸一化畫在同一張圖上。
