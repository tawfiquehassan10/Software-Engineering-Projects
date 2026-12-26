# Swing Lab

A local, browser-based research tool that grades swing trade setups in technology, semiconductor and energy stocks. Every price level is calculated from market data, every catalyst has a source, and fixed rules set the grade.

**Status:** Modules 1 and 2 of 4 are built and tested: the data layer, and the chart evidence (trend, patterns, key levels, momentum, volume and market regime). Research and grading, then the dashboard, are next. The design is in [ARCHITECTURE.md](ARCHITECTURE.md).

## Set up (Windows, Python 3.12)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-core.txt
```

## Use

```powershell
.venv\Scripts\python -m data feed QQQ SMH XLE XLK
.venv\Scripts\python -m data feed NVDA AMD MU TSM
.venv\Scripts\python -m data update
.venv\Scripts\python -m data health
.venv\Scripts\python -m data show NVDA 6h
.venv\Scripts\python -m features NVDA
```

QQQ, SMH, XLE and XLK are needed for the market regime and relative strength.

It works without an account, using Yahoo Finance. To use Alpaca, copy `.env.example` to `.env` and add your keys.

## Test

```powershell
.venv\Scripts\python -m pytest -n 4
```

For research and education only. Not financial advice, and it never places orders.
