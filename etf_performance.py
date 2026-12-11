from datetime import datetime
from pathlib import Path

import plotly.graph_objects as go
import polars as pl
import yfinance as yf

BASE = Path(__file__).parent
FUND_DIR = BASE / "fund_data"


def get_data_frame(
    code: str,
    start: str = "1970-01-01",
    end: str = datetime.now().strftime("%Y-%m-%d"),
    **kwargs,
) -> pl.LazyFrame:
    plain_code = code[:-3]

    file_name = (
        f"data/tw/{plain_code}.parquet" if ".TW" in code else f"data/us/{code}.parquet"
    )

    start_date = datetime.strptime(start, "%Y-%m-%d").date()
    end_date = datetime.strptime(end, "%Y-%m-%d").date()

    if Path(file_name).is_file():
        return pl.scan_parquet(file_name).filter(
            pl.col("Date").cast(pl.Date).is_between(start_date, end_date)
        )
    print("start downloading...")
    pd_df = yf.download(code, start=start, end=end, group_by="ticker", **kwargs)
    if pd_df is None or pd_df.empty:
        raise Exception(f"Unable to find {code}")

    pd_df = pd_df.reset_index()

    # 攤平 MultiIndex：第二層(Price)有值就取，否則取第一層(Ticker, 例如 Date)
    pd_df.columns = [price or ticker for ticker, price in pd_df.columns]

    pl_df = pl.from_pandas(pd_df)
    Path(file_name).parent.mkdir(parents=True, exist_ok=True)
    pl_df.write_parquet(file_name)

    return pl_df.lazy().filter(
        pl.col("Date").cast(pl.Date).is_between(start_date, end_date)
    )


def get_fund_frame(
    name: str,
    start: str = "1970-01-01",
    end: str = datetime.now().strftime("%Y-%m-%d"),
) -> pl.LazyFrame:
    """Load a fund NAV CSV from fund_data/ as Date / Close / Volume."""
    file_name = FUND_DIR / f"{name}_nav.csv"
    if not file_name.is_file():
        raise FileNotFoundError(f"Unable to find fund NAV file: {file_name}")

    start_date = datetime.strptime(start, "%Y-%m-%d").date()
    end_date = datetime.strptime(end, "%Y-%m-%d").date()

    return (
        pl.scan_csv(file_name, try_parse_dates=True)
        .select(
            pl.col("date").alias("Date"),
            pl.col("nav").alias("Close"),
            pl.lit(0).alias("Volume"),
        )
        .filter(pl.col("Date").is_between(start_date, end_date))
    )


def fetch_and_draw(symbols: list[str], funds: list[str] | None = None):
    funds = funds or []
    targets = symbols + funds
    stocks = [
        (
            stock_id,
            get_data_frame(
                stock_id + ".TW",
            ),
        )
        for stock_id in symbols
    ] + [
        (
            fund,
            get_fund_frame(
                fund,
            ),
        )
        for fund in funds
    ]

    common_start = max(
        lf.select(pl.col("Date").cast(pl.Date).min()).collect().item()
        for _, lf in stocks
    )

    lf: pl.LazyFrame | None = None
    for target, stock_lf in stocks:
        s = (
            stock_lf.filter(
                (pl.col("Date").cast(pl.Date) >= common_start)
                & pl.col("Close").is_not_null()
            )
            .select(
                pl.col("Date").cast(pl.Date).alias("date"),
                pl.col("Close").alias(target),
                pl.col("Volume").alias(f"{target}_volume"),
            )
            .sort("date")
        )

        lf = s if lf is None else lf.join(s, how="inner", on="date")

    assert lf is not None

    df = (
        lf.sort("date")
        .with_columns(
            [
                expr
                for target in targets
                for expr in (
                    (
                        (pl.col(target) - pl.col(target).first())
                        / pl.col(target).first()
                        * 100
                    ).alias(target + "_index"),
                )
            ],
        )
        .collect()
    )

    fig = go.Figure()

    for symbol in targets:
        fig.add_trace(
            go.Scatter(
                x=df["date"], y=df[f"{symbol}_index"], name=symbol, legendgroup=symbol
            )
        )

    fig.update_layout(hovermode="x unified")
    fig.show()


def main():
    stock_ids = ["0050"]
    fund_ids = ["allianz"]
    fetch_and_draw(stock_ids, fund_ids)


if __name__ == "__main__":
    main()
