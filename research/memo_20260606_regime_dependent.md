# Research Memo — Regime-Dependent Cycle

## Step 1: Source Scan

1. **Time Series Momentum** (AQR / Moskowitz, Ooi, Pedersen). Core claim: trailing returns contain persistent information across asset classes and horizons. Testable mapping: use trailing return ranks as the within-regime sleeve selector. Tested on diversified multi-asset futures and asset classes. Limitation here: only ETF data and a smaller universe, so cross-sectional breadth is thinner. citeturn0search2

2. **Time Series Momentum and Volatility States** (Pettersson). Core claim: momentum works better in low-volatility states than in high-volatility states. Testable mapping: add a volatility gate so exposures are reduced or switched when realized vol is elevated. Tested on daily asset data with state conditioning. Limitation here: daily state estimates can be noisy and may over-filter on sharp rebounds. citeturn0search3

3. **International Asset Allocation with Regime Switching: Evidence from the ETFs** (Jiang). Core claim: Markov regime-switching can improve ETF allocation versus static allocation after costs. Testable mapping: detect latent market state and condition the sleeve choice on that state. Tested on daily ETF data. Limitation here: hidden-state models may overfit with ~3.8k train observations. citeturn0search1

4. **International Asset Allocation With Regime Shifts** (Bekaert / Columbia working paper). Core claim: regime shifts meaningfully change the preferred allocation toward lower-volatility assets. Testable mapping: switch toward defensive sleeves in stressed regimes and growth sleeves in calmer regimes. Tested in international asset allocation settings. Limitation here: regime estimates are uncertain and may be unstable on a small ETF universe. citeturn0search19

## Step 2: Candidate Strategy Families

### Candidate A — Dual-Sleeve Regime Rotation (selected)
- **Family name:** Regime-gated growth vs defense rotation
- **Signal definition:**
  - `risk_on = (SPY_63d_return > 0) AND (SPY_close > SPY_126dma) AND (SPY_63d_vol <= SPY_126d_vol_baseline)`.
  - If `risk_on`, rank growth ETFs `{SPY, QQQ, IWM, EFA, EEM, VNQ}` by 126-day total return excluding the last 21 trading days.
  - Else rank defensive ETFs `{TLT, IEF, LQD, GLD, HYG}` by the same trailing return rule.
- **Required data fields:** daily adjusted close prices for the ETF universe.
- **Portfolio construction rule:** equal-weight the top 2 eligible ETFs in the active sleeve; otherwise hold cash.
- **Expected economic edge:** capture upside when equity regimes are calm, but shift toward defensive assets when the market is under stress.
- **Expected failure modes:** whipsaws around regime boundaries, late switch after fast crashes, and cash drag when the gate is too strict.
- **Leakage risk:** low; all inputs are trailing only.
- **Implementation complexity:** moderate.

### Candidate B — Hidden Regime Model Allocation
- **Family name:** 2-state HMM tactical allocation
- **Signal definition:** fit a 2-state Gaussian HMM on a rolling 252-day window using SPY daily returns and 21-day realized volatility; infer the current latent state; map state 0 to growth sleeve and state 1 to defensive sleeve.
- **Required data fields:** daily adjusted close prices and derived returns/volatility.
- **Portfolio construction rule:** sleeve weights come from state probability; within each sleeve, equal-weight the top 2 ETFs by trailing return.
- **Expected economic edge:** latent states may detect shifts earlier than hard thresholds.
- **Expected failure modes:** state-label instability, overfitting, and sample scarcity.
- **Leakage risk:** low if rolling only, but model-selection risk is high.
- **Implementation complexity:** complex.

### Candidate C — Breadth-and-Correlation Stress Filter
- **Family name:** breadth/correlation stress rotation
- **Signal definition:** compute the fraction of ETFs above their 126-day MA and the 63-day average pairwise correlation among growth ETFs; define risk-on when breadth > 60% and correlation is below its 126-day average.
- **Required data fields:** daily adjusted close prices for all ETFs.
- **Portfolio construction rule:** risk-on allocates to the top 3 growth ETFs by trailing return; risk-off allocates to the top 2 defensive ETFs by trailing return.
- **Expected economic edge:** breadth and correlation jointly proxy participation and stress.
- **Expected failure modes:** noisy breadth in a small universe; unstable correlation estimates.
- **Leakage risk:** low.
- **Implementation complexity:** moderate.

## Step 3: Selection Rationale

**Selected candidate:** Candidate A.

**Why selected:**
- It is the cleanest regime-dependent design: one detection rule, two sleeves, and no latent-state fitting.
- The literature supports both trend persistence and volatility-state conditioning, and regime-switching ETF allocation has empirical support. citeturn0search2turn0search3turn0search1turn0search19
- It is simpler and less overfit-prone than HMM-based allocation, which matters for this train sample size.

**Why not Candidate B:**
- More flexible, but too much model risk for the available sample.
- Hidden-state estimation is hard to stabilize on daily ETF data.

**Why not Candidate C:**
- Conceptually useful, but correlation/breadth estimates are noisier and may flip too often.

**Expected edge:** better drawdown control than a single-sleeve trend rule while preserving trend participation in favorable regimes.

**Simpler baseline:** a single-sleeve trend filter is the simplest baseline, but this cycle is explicitly about regime dependence, so the dual-sleeve gate is the first meaningful structural test.
