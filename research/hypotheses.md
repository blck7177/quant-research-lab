# Hypotheses

## 2026-06-06
- Research question: Can a volatility-conditioned time-series momentum rule improve long-only allocation among SPY, QQQ, TLT, and GLD on the train split?
- Hypothesis: Assets with positive trailing total return and below-normal realized volatility will outperform as target weights, because trend persistence is stronger in calmer states.
- Economic intuition: Momentum can persist due to slow information diffusion and investor herding, while high-volatility regimes often generate whipsaws and false breakouts.
- Data required: Daily adjusted prices for SPY, QQQ, TLT, GLD through 2015-12-31.
- Leakage check: Signals use only trailing windows ending at each rebalance date; no validation/test data; no future returns.
- What could make it fail: abrupt reversals, prolonged volatility spikes, or too few eligible assets after the filter.
- Sources supporting it: AQR time-series momentum; volatility-state trend literature; trend-following allocation research.
- Status: ready for implementation
