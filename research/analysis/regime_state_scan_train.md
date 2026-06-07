# Regime State Scan (train only)

## Universe
Tickers: DBC, EEM, EFA, GLD, HYG, IEF, IWM, LQD, QQQ, SPY, TLT
Rows: 4,024; start=2000-01-03; end=2015-12-30

## Regime Diagnostics
     state  count  avg_next_21d_spy  avg_next_21d_breadth  avg_corr63
   risk_on   1415          0.009138              0.791070    0.257496
transition    717          0.012154              0.585394    0.287947
  risk_off   1892         -0.001558              0.302374    0.382660

## Candidate Comparison
                      sharpe    max_dd      cagr  turnover  avg_cash
strategy                                                            
regime_sleeve       0.584817 -0.204535  0.068988  0.748148  0.100000
corr_gate           0.531435 -0.208877  0.059915  0.840502  0.236559
baseline_vol_trend  0.527783 -0.270170  0.051758  0.730464  0.236559