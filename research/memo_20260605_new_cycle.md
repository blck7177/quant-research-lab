# Research Memo — New Cycle

## Step 1: Source Scan

1. **AQR — Time Series Momentum** citeturn0search18
   - Core claim: trend persistence exists across many asset classes and horizons; momentum effect persists for about a year.
   - Testable rule: rank ETFs by trailing total return and/or require positive price trend before allocating.
   - Data tested: multi-asset futures and broad asset classes.
   - Limitation for this lab: only 4 ETFs and daily data, so cross-asset breadth is limited and effects may be noisier.

2. **Clare, Smith, Thomas — The Trend is Our Friend** citeturn0search2
   - Core claim: momentum/trend-following can improve global asset allocation, especially alongside risk parity ideas.
   - Testable rule: combine trailing return with inverse-volatility sizing across ETFs.
   - Data tested: global asset allocation / diversified portfolios.
   - Limitation: our universe is much smaller and more U.S.-centric.

3. **Baltas — Trend-Following, Risk-Parity and the Influence of Correlations** citeturn0search3
   - Core claim: correlations and risk-on/risk-off structure matter materially for trend-following allocation.
   - Testable rule: gate or scale exposures using correlation or dispersion regime filters; prefer lower-correlation assets.
   - Data tested: diversified multi-asset portfolios.
   - Limitation: we only have a small ETF set; correlation estimates may be unstable.

4. **Pettersson — Time Series Momentum and Volatility States** citeturn0search6
   - Core claim: time-series momentum is more profitable in low or declining risk states.
   - Testable rule: only take trend exposure when recent realized volatility is below its own moving average.
   - Data tested: futures and volatility-state conditioning.
   - Limitation: low sample size in a small ETF universe can make state conditioning sparse.

## Step 2: Candidate Strategy Families

### Candidate A — Time-Series Momentum with Volatility Filter
- Family name: Volatility-Conditioned Trend Rotation
- Signal definition: for each ETF, compute 126-day total return excluding the most recent 5 trading days; compute 63-day realized volatility; active only if 63-day volatility is below its 126-day average.
- Required data fields: daily adjusted close prices.
- Portfolio construction rule: equal-weight among eligible ETFs with positive trend signal; otherwise hold cash.
- Expected economic edge: trend persistence plus avoidance of high-volatility whipsaws.
- Expected failure modes: sharp V-reversals, prolonged range-bound markets, sparse eligible assets.
- Leakage risk: low if only trailing windows are used.
- Implementation complexity: simple.

### Candidate B — Cross-Sectional Trend with Risk Parity Sizing
- Family name: Cross-Asset Rank + Inverse Volatility
- Signal definition: rank ETFs by 63-day total return and price above 126-day moving average; size each selected ETF inversely to its 63-day realized volatility.
- Required data fields: daily adjusted close prices.
- Portfolio construction rule: invest only in the top 1–2 ranked ETFs; normalize inverse-vol weights to sum to 1.
- Expected economic edge: capture relative strength while avoiding concentration in the most volatile winner.
- Expected failure modes: leadership reversals, crowded regime shifts, unstable rank changes.
- Leakage risk: low if rankings and vol use trailing data only.
- Implementation complexity: simple.

### Candidate C — Regime-Gated Defensive Rotation
- Family name: Market Regime Gate + Defensive Asset Preference
- Signal definition: if SPY 63-day return > 0 and SPY price > 126-day MA, treat regime as risk-on; otherwise risk-off. In risk-off, overweight TLT and GLD; in risk-on, overweight SPY and QQQ.
- Required data fields: daily adjusted close prices.
- Portfolio construction rule: fixed weights within the selected regime, e.g. 60/40 across regime-preferred assets.
- Expected economic edge: exploit equity trend regimes and flight-to-safety behavior.
- Expected failure modes: whipsaw regime changes, bond/equity correlation shifts, missed rallies.
- Leakage risk: low if gate uses only trailing data.
- Implementation complexity: moderate.

## Step 3: Selection Rationale

**Selected candidate:** Candidate A — Volatility-Conditioned Trend Rotation.

**Why selected:**
- It is closest to the strongest broad literature support on time-series momentum and volatility-state conditioning. The source scan suggests trend persistence is real, and that trend works better in calmer states. citeturn0search18turn0search6
- It is implementable with the available daily ETF data and stays inside the long-only, train-only constraints.
- It gives a clean mechanism for reducing whipsaw risk without adding complex regime estimation.

**Why not the others:**
- Candidate B: useful, but cross-sectional ranking on only four ETFs is thin and more unstable.
- Candidate C: plausible, but it hard-codes a binary regime gate that may be too brittle for this small sample.

**Expected edge:** trend persistence plus state-dependent exposure reduction when volatility is elevated.

**Likely failure modes:** sudden reversals, missing fast recoveries, and too few eligible assets after the volatility filter.

**Baseline note:** a simple unfiltered trend rule is the simplest baseline, but the volatility filter is the first meaningful improvement because the literature specifically suggests trend is stronger in low-volatility states. citeturn0search6turn0search3
