# Data Policy

The agent may search for public market data sources.

The agent may collect data only through:

```bash
/home/ubuntu/quant-research-lab/wrappers/qrlab_collect
```

Every dataset must have a manifest.

Required manifest fields:

```text
dataset_id
source
download_timestamp
tickers
fields
frequency
adjustment_method
start_date
end_date
missing_data_treatment
survivorship_risk_note
license_usage_note
```

Standard output paths:

```text
data/processed/prices.parquet
data/processed/returns.parquet
data/manifests/<dataset_id>.json
```

Do not mix data sources without separate manifests.

Do not use data outside the train split during Phase 1A.

Do not use future information to create features or weights.
