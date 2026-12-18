"""Load the PakBus GTFS feed and keep only the services in scope.

Scope (see README): Peshawar BRT routes listed under TransPeshawar, Karachi
routes listed under the Sindh Mass Transit Authority agency entry, and
Islamabad routes listed under the Capital Development Authority that stay
inside Islamabad Capital Territory. Every other agency in the feed is
dropped here and never analysed.
"""
import io
import re
import zipfile

import numpy as np
import pandas as pd
from shapely import contains_xy

from config import ICT_TOLERANCE_M, SCOPE, SOURCES
from geo import LocalProjection

FILES = ["agency", "routes", "route_networks", "networks", "trips", "stop_times", "stops",
         "shapes", "calendar", "pakbus_patterns", "pakbus_pattern_stops"]


def read_feed():
    z = zipfile.ZipFile(SOURCES["pakbus_gtfs"]["file"])
    return {f: pd.read_csv(io.BytesIO(z.read(f + ".txt")), dtype={"stop_id": str, "route_id": str,
                                                                    "shape_id": str, "pattern_id": str})
            for f in FILES}


def scoped(feed, city, boundary=None):
    """Return (routes, patterns, pattern_stops, excluded) for one city."""
    rule = SCOPE[city]
    r = feed["routes"].merge(feed["route_networks"], on="route_id", how="left") \
                      .merge(feed["networks"], on="network_id", how="left")
    r = r[r.agency_id.isin(rule["agency_ids"])].copy()
    if rule["desc_city"]:
        r = r[r.route_desc.str.contains(rf"\b{rule['desc_city']}\.", regex=True)]
    pats = feed["pakbus_patterns"]
    ps = feed["pakbus_pattern_stops"].merge(feed["stops"], on="stop_id", how="left")
    excluded = pd.DataFrame(columns=["route_id", "route_short_name", "reason"])

    if city == "islamabad":
        # Keep a CDA route only if all its stops fall inside ICT (plus tolerance).
        c = boundary.centroid
        proj = LocalProjection(c.x, c.y)
        area = proj.geom(boundary).buffer(ICT_TOLERANCE_M)
        keep, drop = [], []
        for rid in r.route_id:
            pids = pats.loc[pats.route_id == rid, "pattern_id"]
            s = ps[ps.pattern_id.isin(pids)]
            x, y = proj.xy(s.stop_lon.values, s.stop_lat.values)
            inside = contains_xy(area, x, y)
            (keep if inside.all() else drop).append((rid, int((~inside).sum()), len(s)))
        r_drop = r[r.route_id.isin([d[0] for d in drop])]
        excluded = pd.DataFrame({
            "route_id": r_drop.route_id,
            "route_short_name": r_drop.route_short_name,
            "reason": "some stops lie outside Islamabad Capital Territory",
        })
        r = r[r.route_id.isin([k[0] for k in keep])]

    p = pats[pats.route_id.isin(r.route_id)].copy()
    s = ps[ps.pattern_id.isin(p.pattern_id)].copy()
    r["women_only"] = r.route_desc.str.contains("Women-only", case=False)
    r["stated_headway_min"] = r.route_desc.str.extract(r"every (\d+) min")[0].astype(float)
    span = r.route_desc.str.extract(r"(\d\d:\d\d) to (\d\d:\d\d)")
    r["stated_first"], r["stated_last"] = span[0], span[1]
    return r.reset_index(drop=True), p, s, excluded


def weekday_timetable(feed, route_ids):
    """Departures from the first stop of each weekday trip, by route and direction."""
    cal = feed["calendar"]
    weekday_services = set(cal.loc[cal.monday == 1, "service_id"])
    t = feed["trips"]
    t = t[t.route_id.isin(route_ids) & t.service_id.isin(weekday_services)]
    if t.empty:
        return pd.DataFrame(columns=["route_id", "direction_id", "dep_min"])
    st = feed["stop_times"]
    first = st[st.trip_id.isin(t.trip_id)].sort_values("stop_sequence").groupby("trip_id").head(1)
    first = first.merge(t[["trip_id", "route_id", "direction_id"]], on="trip_id")
    hms = first.departure_time.str.split(":", expand=True).astype(int)
    first["dep_min"] = hms[0] * 60 + hms[1] + hms[2] / 60
    return first[["route_id", "direction_id", "dep_min"]]


def headway_summary(tt):
    """Per route: weekday departures (busier direction), span, median morning headway."""
    rows = []
    for (rid, d), g in tt.groupby(["route_id", "direction_id"]):
        dep = np.sort(g.dep_min.values)
        am = dep[(dep >= 7 * 60) & (dep < 10 * 60)]
        hw = float(np.median(np.diff(am))) if len(am) >= 3 else np.nan
        rows.append({"route_id": rid, "direction_id": d, "weekday_departures": len(dep),
                     "first_departure": _hhmm(dep.min()), "last_departure": _hhmm(dep.max()),
                     "median_headway_07_10_min": hw})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values("weekday_departures", ascending=False).groupby("route_id").head(1)


def _hhmm(m):
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"


def clean_name(s):
    return re.sub(r"\s+", " ", str(s)).strip()
