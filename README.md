## Installation
- uv sync

## Execution
- uv run python etf_performance.py
- uv run python fund_nav_daily.py

`fund_nav_daily.py` 比較野村中小基金（WMF000034 / TW000T3207Y5）與安聯台灣科技基金（WMF001876 / TW000T3604Y3）的每日淨值，資料來源是 MoneyDJ 淨值表（網頁表格抓取，非官方 API，MoneyDJ 改版可能失效），淨值資料在 `fund_data/`，執行後會產生 `fund_nav_daily.html`。
