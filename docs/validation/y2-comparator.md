# Y2 validation comparator

`tools/compare-validation.py` compares two interval-mean hydrographs without importing storm2flow internals. It refuses a manifest with missing acceptance fields or a reference whose `flow_semantics` is not `interval_mean`.

Example:

    python tools/compare-validation.py --manifest examples/validation/y2-case.json --observed data/y2/observed-hydrograph.csv --modeled results/y2/hydrograph.csv --output results/y2/comparison.json

The comparator requires the observed and modeled files to have the same contiguous time grid and the manifest `time_step_h`. It keeps peak-flow relative error, volume relative error, and peak-interval start error separate. It does not convert instantaneous discharge to an interval mean and does not infer missing time coverage. The observed CSV must contain `start_time_h`, `end_time_h`, and `mean_flow_m3s`. The manifest `expected_*` fields are retained provenance fields; the observed CSV is the reference used for error calculation, so those fields are reported but not silently substituted.
