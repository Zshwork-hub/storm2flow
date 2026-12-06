# Y2 validation comparator

`tools/compare-validation.py` compares two interval-mean hydrographs without importing storm2flow internals. It refuses a manifest with missing acceptance fields or a reference whose `flow_semantics` is not `interval_mean`.

Example:

    python tools/compare-validation.py --manifest examples/validation/y2-case.json --observed data/y2/observed-hydrograph.csv --modeled results/y2/hydrograph.csv --output results/y2/comparison.json

The report keeps peak-flow relative error, volume relative error, and peak-interval start error separate. It does not convert instantaneous discharge to an interval mean and does not infer missing time coverage. The observed CSV must contain `start_time_h`, `end_time_h`, and `mean_flow_m3s`.
