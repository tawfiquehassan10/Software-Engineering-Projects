# Swing Lab architecture

A local research and grading tool for 3 to 30 day swing trades in US technology, semiconductor and energy stocks. It runs on Windows and opens in a browser. For any ticker it answers: *how strong is this setup right now, what is the evidence, and where is it wrong?*

It does not predict prices, and it never places orders. It is for research and education, not financial advice.

## Principles

1. **No invented numbers.** Every price, level and average is calculated from stored market data. Every catalyst has a source and a date. If something is missing, the report says "missing".
2. **Rules decide the grade.** The same data always gives the same grade, and each grade lists the evidence behind it.
3. **Point in time.** Each report shows when its data was current, and past grades use only what was knowable then.
4. **"Hold" is a real answer.** Mixed evidence or poor risk-to-reward is never dressed up as a Buy.

## How it flows

```
 ticker ──> validate ──> live prices (Alpaca, else Yahoo) ──> clean ──> 8 timeframes     Module 1
                                                                          │
              ┌───────────────────────────────────────────────────────────┤
              v                                                           v
   market regime (QQQ, SMH, XLE)                 patterns, levels, trend, momentum, volume   Module 2
              │                                                           │
              │        earnings, news, analyst changes, FOMC and CPI      │
              │                             │                             │
              └──────────────> grading rules and trade setup <────────────┘          Module 3
                                            v
              report ──> dashboard ──> saved grades ──> how did they turn out?       Module 4
```

| Folder | Holds |
| --- | --- |
| `data/` | Calendar, price sources, cleaning, store, resampling |
| `features/` | Regime, patterns, levels, momentum, volume |
| `research/` | Earnings, news and macro events |
| `grading/` | Scoring rules, trade setup, report |
| `backtest/` | Track record of the technical grade |
| `app/` | Browser dashboard |
| `tests/` | Tests, led by the lookahead suite |
| `storage/` | Local database and Parquet files (not committed) |

## Module 1: data

### Two base series, eight timeframes

| Timeframe | Built from | One bar is |
| --- | --- | --- |
| `6h` | hourly | 03:30-09:30, 09:30-15:30 or 15:30-21:30 New York time |
| `12h` | hourly | 09:30-21:30 (day and after-hours) or 21:30-09:30 (pre-market) |
| `1d` | daily | one regular session |
| `3d` `5d` `12d` | daily | that many consecutive sessions |
| `1mo` `6mo` | daily | calendar month, calendar half-year |

- **Why 09:30 anchors.** Midnight-anchored bars mix pre-market with the open. Anchoring at the open means no hourly bar crosses a boundary and no bar mixes two trading days. On early-close days the last after-hours hour can overrun 15:30; the bar's `available_at` moves later to match.
- **Why session counts are fixed.** The 3, 5 and 12 session grids are counted from 1980 for every ticker, so bars line up across stocks and never shift when more history is loaded. `5d` is five sessions, which is not always Monday to Friday.
- **Holidays and early closes** come from the NYSE calendar, not from gaps in the data.

### The no-lookahead contract

Every bar carries `available_at`, the first moment it could have been known: the end of its window, or 15 minutes after the close for daily data. Reading "as of" time t returns only bars with `available_at <= t`. A bar still forming is never returned unless asked for, and is then rebuilt from base data known at t.

The tests check this four ways for all 8 timeframes:

1. **Truncation:** cutting the data at t and rebuilding equals filtering the full result at t.
2. **Poison:** corrupting everything after t changes nothing known at t.
3. **Independent rebuild:** a slow, separately written implementation gives the same bars.
4. **Test the tests:** deliberately leaky versions must be caught.

### Traps in the data, and what happens

| Trap | Handling |
| --- | --- |
| Yahoo after-hours bars have no volume, and their highs and lows are not reliable or split-adjusted | Highs and lows ignored; prices more than about 42% above or 30% below the last regular close rejected |
| Yahoo after-hours quotes sometimes jump 15-35% for one hour, then vanish | A jump inside a no-volume hour is held back. If it is real, the next hour opens there and it is accepted, at most an hour late |
| A split makes new rows disagree with stored ones | Detected from overlapping rows; stored history rescaled in the same transaction |
| Dividend-adjusted prices rewrite the past at each payment | Not used. Prices are split-adjusted only; dividends are stored separately |
| Today's bar is still moving | Not stored until complete |
| The same rows are fetched twice | Primary key on ticker, series and time; updates replace, never append |
| Yahoo keeps about 3 years of hourly data | Stored rows are kept, so history grows from the first day of use. Alpaca extends it further back |

### Known limits

- Yahoo is unofficial and can change without notice. Alpaca support is tested against simulated responses until real keys are added.
- Sources correct old bars. The store keeps the latest version, so it is point-in-time for *availability*, not for *later corrections*.
- `6mo` gives two bars a year. It is background context only.

## Module 2: chart evidence

Reports facts and how they were measured. It does not grade. `python -m features NVDA` prints it, and `--as-of 2025-04-10` shows what was known on that day.

| Part | How it is measured |
| --- | --- |
| Swing points | A turn counts once price closes 2 ATRs away from it. Each one carries the later bar that confirmed it |
| Trend | Price, 21 EMA, 50 SMA and 200 SMA against each other, plus rising or falling swings. Six checks; three quarters must agree for Up or Down. Daily is the main view, `5d` the bigger picture, `6h` the entry |
| Key levels | Swing points of the last two years, grouped within 0.75 ATR, with the number of touches |
| Momentum | RSI 14 with divergence, MACD 12/26/9 |
| Volume | Volume on up days against down days, and accumulation against distribution days, over 25 sessions |
| Relative strength | Return minus that of QQQ and XLK over 21 and 63 sessions |
| Regime | QQQ (counted double), SMH and XLE, each Bull, Bear or Sideways from its 200-day average, 50-day average and drawdown. A change must last 5 sessions to count |

### Patterns

Bull flag, cup and handle, ascending triangle, double bottom, head and shoulders, breakdown retest and range. Each has written limits on size, length and symmetry in ATRs, so the rules mean the same for a calm stock and a wild one. Each result has a stage, a trigger, a price that proves it wrong, a measured move, and whether the breakout had volume of at least 1.3 times normal. No match is reported as "no clear pattern". `fit` is how well the shape matches its definition, not a chance of success.

**Patterns alone prove little.** The detector was run on ten stocks and ETFs, then on the same days shuffled into random order:

| Share of days showing | Real prices | Shuffled |
| --- | --- | --- |
| Bull flag | 14.4% | 14.0% |
| Cup and handle | 6.8% | 5.8% |
| Double bottom | 5.5% | 5.5% |
| Breakdown retest | 4.2% | 3.2% |
| Ascending triangle | 4.2% | 6.1% |
| Head and shoulders | 0.9% | 0.9% |
| Range | 15.3% | 13.4% |

Shapes appear by chance about as often as in real markets. So a pattern is used mainly to place the entry, stop and target, and must not lift a grade without support from trend, volume and the market. Whether they carry any extra information is for the track record in Module 4 to show.

### Checks

- Every result at a past bar is identical when later bars are removed or corrupted. A planted leak, using a swing before it was confirmed, must be caught.
- Each pattern is tested on a hand-drawn example, through its stages, and against near-misses.
- A stock split changes no conclusion.

## Module 3: research and grading

`python -m grading NVDA` refreshes prices, gathers catalysts and prints the full report. `--brief` prints one line per stock, best first. `--as-of 2025-04-10` gives the technical grade as it stood that day.

### Catalysts, without a paid service

| Evidence | Source | Scored? |
| --- | --- | --- |
| Next earnings date, confirmed or estimated | Yahoo Finance | No, it limits the grade |
| Last earnings: result against estimates, and the next session's move against QQQ | Yahoo Finance, stored prices | Yes, for 60 days |
| Analyst upgrades, downgrades and price targets | Yahoo Finance | Yes, for 30 days, one voice per firm |
| Company filings | SEC filings through Yahoo Finance | Only a notice of a late financial report |
| Fed rate decisions | Federal Reserve calendar | No, flagged when close |
| US inflation reports (CPI) | Saved list in `research/cpi_dates.csv` | No, flagged when close |
| Headlines | Yahoo Finance | Never. Shown with a link, for reading only |

- Each section is fetched alone. If one fails, the report says it is missing and the grade cannot be Strong Buy.
- The BLS website does not allow automated access, so the CPI dates are a saved list for 2027, each confirmed by at least three independent pages. Add new dates each year; the report says so when the list runs out.
- There is no past version of the news, so `--as-of` grades leave catalysts out.

### Scoring

Each pillar scores from -100 (bearish) to +100 (bullish), and the report lists every point with its reason.

| Pillar | Weight | Made of |
| --- | --- | --- |
| Chart and structure | 40% | Daily trend 45, bigger picture 15, market regime 15, pattern up to 25 |
| Momentum and volume | 25% | Volume 30, strength against QQQ 25, RSI 15, MACD 15, divergence 15 |
| Catalysts | 25% | Analyst changes up to 30, targets 20, earnings result 15, reaction 25, late report -25 |
| Risk-to-reward | 10% | 1:1.5 scores nothing, 1:3 is full marks |

Total of +20 is Buy and +45 is Strong Buy; -20 is Sell and -45 is Strong Sell. **These points and cut-offs are judgement, not proven.** They were not tuned on past returns. Module 4 will show whether they mean anything.

Then hard limits apply, whatever the score:

| Condition | Effect |
| --- | --- |
| Risk-to-reward below 1:2, or nowhere sensible for a stop | No better than Hold |
| Daily trend is down | No better than Hold |
| Risk-to-reward below 1:2.5 | No better than Buy |
| Daily trend not clearly up, or market regime is Bear | No better than Buy |
| Earnings within 7 trading days | Gap risk flagged, no better than Buy |
| No clear bullish pattern, or no volume confirmation | No better than Buy |
| Entry not ready yet | No better than Buy |
| Catalyst data missing | Shown as missing, counted as zero, no better than Buy |
| Prices out of date | No grade |

Strong Sell needs a confirmed downtrend, a failed retest of broken support and a negative catalyst. Without all three, the worst grade is Sell. A poor entry for a buyer is never by itself a reason to sell.

**Confidence (1 to 10)** measures how complete the evidence is and how well the pillars agree. It is not a chance of profit.

### Trade setup

- **Entry** is at the trigger of a bullish pattern that is in play or close to it, otherwise just above the nearest support.
- **Stop** goes where the idea is proven wrong, at least one ATR below the entry.
- **Target 1** is the nearest resistance with two or more touches, the 52-week high, or the pattern's measured move, whichever comes first. Nothing beyond 6 ATRs is used, which is about as far as 30 sessions normally allow.
- **Risk-to-reward** is measured to target 1 from the top of the entry zone, the least flattering way to count it.

### Saved grades

Every live grade is stored with all its evidence and the version of the rules, and is never edited. This is the start of the real track record.

### Possible later addition

An AI-written summary, using an API key. It would receive only the gathered evidence, could not change the grade, and any number not in the evidence would be rejected. The tool is complete without it.

## Module 4: dashboard and track record (planned)

Streamlit, in four pages:

1. **Watchlist:** every stock ranked by grade, with the market regime on top.
2. **Report:** the full analysis beside a chart with the levels drawn on it.
3. **Track record:** how each grade turned out after 5, 10 and 20 sessions, against simply holding QQQ.
4. **Ticker feeder:** add stocks and check data health.

### Checking whether the grades mean anything

- The technical pillars are replayed over history with slippage and commission: win rate, profit factor, drawdown and Sharpe ratio.
- **Catalysts cannot be replayed fairly**, because there is no record of what was known on each past day. Backtests cover the technical part only and are labelled that way.
- Every live grade has been saved with its evidence since Module 3. That becomes the real track record.
- The stock list is hindsight: names were picked partly because they already rose. Results are always shown next to buying and holding the same list.

## What was left out, and why

Price-prediction models were dropped. A few dozen related stocks are little evidence for a trustworthy forecast, and a wrong forecast with a precise score is worse than none. Fixed rules can be read, tested and argued with.
