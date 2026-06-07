# Strategy Contract

Each strategy must be a Python file under:

```text
strategies/
```

Each strategy must expose:

```python
def generate_weights(context) -> pd.DataFrame:
    ...
```

The returned DataFrame must satisfy:

```text
index = rebalance dates
columns = tickers
values = target weights
```

Phase 1A constraints:

```text
long-only
no leverage
no shorting
weights >= 0
sum(weights) <= 1
unused weight = cash
```

The strategy may internally compute signals, scores, rankings, or filters.

The final output must be target portfolio weights, not raw signals.

The strategy must not:

* read validation or test data
* read files outside approved data paths
* modify engine, tools, protocols, or locked configs
* access broker APIs
* use live trading endpoints
