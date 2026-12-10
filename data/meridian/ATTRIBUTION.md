# Attribution

`geo_all_channels.csv` is Google Meridian's simulated geo-level dataset, downloaded unchanged from
https://github.com/google/meridian (path `meridian/data/simulated_data/csv/geo_all_channels.csv`).

Copyright Google LLC. Licensed under the Apache License, Version 2.0 (see `LICENSE` in this folder).

This demo reads only the `geo`, `time`, `conversions` and `population` columns. The media columns are dropped,
so the file stands in for a panel of regional outcomes. All lifts are injected by this demo's evaluation harness.
