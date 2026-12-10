"""Regional KPI panels: one row per region, one column per period.

The engine never sees users, devices or impressions. A panel is just aggregated totals per region per day/week,
which is all an advertiser (or a delivery app) has to share.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Panel:
    name: str
    kpi: str
    freq: str  # "D" daily or "W" weekly
    units: list[str]
    periods: list[str]  # ISO dates, sorted
    values: list[list[float]]  # values[unit][period]
    labels_ar: dict[str, str] = field(default_factory=dict)

    @property
    def n_units(self) -> int:
        return len(self.units)

    @property
    def n_periods(self) -> int:
        return len(self.periods)

    def index(self, unit: str) -> int:
        try:
            return self.units.index(unit)
        except ValueError:
            raise KeyError(f"unknown region {unit!r}; known: {', '.join(self.units)}") from None

    def period_index(self, date: str) -> int:
        try:
            return self.periods.index(date)
        except ValueError:
            raise KeyError(f"date {date} is not in the panel ({self.periods[0]} to {self.periods[-1]})") from None

    def validate(self) -> None:
        if self.n_units < 6:
            raise ValueError("need at least 6 regions to build controls")
        for u, row in zip(self.units, self.values):
            if len(row) != self.n_periods:
                raise ValueError(f"region {u} has {len(row)} periods, expected {self.n_periods}")
            if any(v < 0 for v in row):
                raise ValueError(f"region {u} has negative values")


def load_meridian(path: str | Path, kpi: str = "conversions") -> Panel:
    """Google Meridian's simulated geo panel -> geo x week KPI panel (media columns dropped)."""
    by_geo: dict[str, dict[str, float]] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            by_geo.setdefault(row["geo"], {})[row["time"]] = float(row[kpi])
    units = sorted(by_geo, key=lambda g: int(g[3:]) if g[3:].isdigit() else g)
    periods = sorted(next(iter(by_geo.values())))
    values = [[by_geo[g][t] for t in periods] for g in units]
    p = Panel("meridian", kpi, "W", units, periods, values)
    p.validate()
    return p


def load_long_csv(path: str | Path, kpi: str = "orders") -> Panel:
    """Long CSV with columns region,date,<kpi>[,region_ar]. Missing cells are an error, not silently filled."""
    cells: dict[str, dict[str, float]] = {}
    labels_ar: dict[str, str] = {}
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if kpi not in (reader.fieldnames or []):
            raise ValueError(f"{path} has no column {kpi!r} (columns: {reader.fieldnames})")
        for row in reader:
            cells.setdefault(row["region"], {})[row["date"]] = float(row[kpi])
            if row.get("region_ar"):
                labels_ar[row["region"]] = row["region_ar"]
    units = list(cells)
    periods = sorted({d for c in cells.values() for d in c})
    values = []
    for u in units:
        missing = [d for d in periods if d not in cells[u]]
        if missing:
            raise ValueError(f"region {u} is missing {len(missing)} dates, first {missing[0]}")
        values.append([cells[u][d] for d in periods])
    freq = "D"
    if len(periods) > 1:
        from datetime import date

        gap = (date.fromisoformat(periods[1]) - date.fromisoformat(periods[0])).days
        freq = "W" if gap == 7 else "D"
    name = Path(path).stem
    p = Panel(name, kpi, freq, units, periods, values, labels_ar)
    p.validate()
    return p


def write_long_csv(panel: Panel, path: str | Path, extra: dict[str, list[list[float]]] | None = None) -> None:
    extra = extra or {}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["region", "region_ar", "date", panel.kpi, *extra])
        for i, u in enumerate(panel.units):
            for t, d in enumerate(panel.periods):
                w.writerow([u, panel.labels_ar.get(u, ""), d, round(panel.values[i][t], 2),
                            *(round(extra[k][i][t], 2) for k in extra)])
