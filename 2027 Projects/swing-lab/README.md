# Swing Lab

A local, browser-based research tool that grades swing trade setups in technology, semiconductor and energy stocks. Every price level is calculated from market data, every catalyst has a source, and fixed rules set the grade.

**Status:** Module 1 of 4, the data layer, is built and tested. Chart evidence, research and grading, and the dashboard are next. The design is in [ARCHITECTURE.md](ARCHITECTURE.md).

## Set up (Windows, Python 3.12)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-core.txt
```

## Use

```powershell
.venv\Scripts\python -m data feed NVDA AMD MU TSM
.venv\Scripts\python -m data update
.venv\Scripts\python -m data health
.venv\Scripts\python -m data show NVDA 6h
```

It works without an account, using Yahoo Finance. To use Alpaca, copy `.env.example` to `.env` and add your keys.

## Test

```powershell
.venv\Scripts\python -m pytest -n 4
```

For research and education only. Not financial advice, and it never places orders.
