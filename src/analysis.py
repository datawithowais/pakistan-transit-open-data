"""Route, stop and walking-catchment measures for each city.

Outputs (all in output/):
  routes_<city>.csv        one row per route in scope
  systems_<city>.csv       one row per network (service brand) in the city
  catchment_<city>.csv     population within 500 m of a stop, by network
  excluded_routes.csv      routes in the feed under an in-scope agency that were left out
  city_summary.csv         headline numbers per city
The raw feed's stop coordinates are not exported.
"""
import json

import geo as geo_mod

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from config import CATCHMENT_M, CITIES, OUT
from feed import clean_name, headway_summary, read_feed, scoped, weekday_timetable
from geo import LocalProjection, line_length_m, load_boundary, population_points


def route_geometry(feed, p, s):
    """Per pattern: ordered stops and a length.

    Uses the feed's shape when the pattern has one; otherwise the straight-line
    distance between consecutive stops, which understates road distance.
    """
    shapes = feed["shapes"]
    out = []
    for _, pat in p.iterrows():
        st = s[s.pattern_id == pat.pattern_id].sort_values("stop_sequence")
        gaps = []
        if len(st) > 1:
            from geo import haversine_m
            gaps = haversine_m(st.stop_lat.values[:-1], st.stop_lon.values[:-1],
                               st.stop_lat.values[1:], st.stop_lon.values[1:]).tolist()
        shp = shapes[shapes.shape_id == pat.shape_id].sort_values("shape_pt_sequence") \
            if isinstance(pat.shape_id, str) else shapes.iloc[0:0]
        if len(shp) > 1:
            length, method = line_length_m(shp.shape_pt_lat, shp.shape_pt_lon), "feed shape"
            coords = list(zip(shp.shape_pt_lon, shp.shape_pt_lat))
        else:
            length, method = float(np.sum(gaps)), "straight line between stops"
            coords = list(zip(st.stop_lon, st.stop_lat))
        out.append({"pattern_id": pat.pattern_id, "route_id": pat.route_id,
                    "direction_id": pat.direction_id, "n_stops": len(st),
                    "length_m": length, "length_method": method,
                    "gaps_m": gaps, "coords": coords,
                    "women_only_pattern": bool(pat.women_only)})
    return pd.DataFrame(out)


STOP_MERGE_M = 60
ALIGNMENT_JACCARD = 0.8


def cluster_points(x, y, radius):
    """Single-linkage clusters of points closer than radius (union-find)."""
    parent = list(range(len(x)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in cKDTree(np.c_[x, y]).query_pairs(radius):
        parent[find(i)] = find(j)
    return np.array([find(i) for i in range(len(x))])


def alignment_groups(sr):
    """Group routes that serve nearly the same set of stop locations.

    Two routes whose stop-location sets overlap by at least 80 percent
    (Jaccard) are counted as one alignment, for example a women-only service
    on the same street as a general service.
    """
    sets = sr.groupby("route_id")["loc"].apply(set).to_dict()
    ids = sorted(sets, key=lambda r: -len(sets[r]))
    group = {}
    for rid in ids:
        for g, members in group.items():
            a, b = sets[rid], sets[g]
            if len(a & b) / len(a | b) >= ALIGNMENT_JACCARD:
                group[g].append(rid)
                break
        else:
            group[rid] = [rid]
    return {m: g for g, ms in group.items() for m in ms}


def analyse_city(feed, key):
    cfg = CITIES[key]
    boundary = load_boundary(cfg["boundary"])
    r, p, s, excluded = scoped(feed, key, boundary)
    geo = route_geometry(feed, p, s)
    tt = weekday_timetable(feed, r.route_id)
    hw = headway_summary(tt)
    if not tt.empty:
        busy = tt.groupby(["route_id", "direction_id"]).size().reset_index(name="n") \
                 .sort_values("n", ascending=False).drop_duplicates("route_id")
        tb = tt.merge(busy[["route_id", "direction_id"]], on=["route_id", "direction_id"])
        tb["hour"] = (tb.dep_min // 60).astype(int)
        hourly = tb.groupby(["route_id", "hour"]).size().reset_index(name="departures") \
                   .merge(r[["route_id", "route_short_name", "route_long_name", "network_name"]], on="route_id")
        hourly.to_csv(OUT / f"departures_by_hour_{key}.csv", index=False)

    # One row per route: the longer of its patterns describes it.
    best = geo.sort_values("length_m", ascending=False).groupby("route_id").head(1)
    spacing = geo.groupby("route_id").gaps_m.apply(lambda g: float(np.median(sum(g, []))) if sum(g, []) else np.nan)
    stops_per_route = s.merge(p[["pattern_id", "route_id"]], on="pattern_id").groupby("route_id").stop_id.nunique()
    routes = r[["route_id", "route_short_name", "route_long_name", "network_name", "women_only",
                "stated_headway_min", "stated_first", "stated_last"]].merge(
        best[["route_id", "length_m", "length_method"]], on="route_id", how="left")
    routes["unique_stops"] = routes.route_id.map(stops_per_route)
    routes["median_stop_spacing_m"] = routes.route_id.map(spacing).round(0)
    routes["length_km"] = (routes.pop("length_m") / 1000).round(1)
    if not hw.empty:
        routes = routes.merge(hw.drop(columns="direction_id"), on="route_id", how="left")
    else:
        for c in ["weekday_departures", "first_departure", "last_departure", "median_headway_07_10_min"]:
            routes[c] = np.nan
    routes["route_long_name"] = routes.route_long_name.map(clean_name)
    routes = routes.sort_values(["network_name", "route_short_name"]).reset_index(drop=True)

    # Stops and how many routes use each. Feeds often give each route its own
    # stop record at a shared kerb, so records within STOP_MERGE_M of each
    # other are treated as one stop location before counting routes.
    sr = s.merge(p[["pattern_id", "route_id"]], on="pattern_id")
    stops = s.drop_duplicates("stop_id").set_index("stop_id")[["stop_name", "stop_lat", "stop_lon"]]
    c0 = boundary.centroid
    proj0 = LocalProjection(c0.x, c0.y)
    stops["loc"] = cluster_points(*proj0.xy(stops.stop_lon.values, stops.stop_lat.values), STOP_MERGE_M)
    sr["loc"] = sr.stop_id.map(stops["loc"])
    loc_routes = sr.groupby("loc").route_id.nunique()
    stops["n_routes"] = stops["loc"].map(loc_routes)
    routes["alignment_group"] = routes.route_id.map(alignment_groups(sr))
    stop_net = sr.merge(r[["route_id", "network_name"]], on="route_id") \
                 .groupby("stop_id").network_name.agg(lambda x: sorted(set(x)))

    # Walking catchment: population within 500 m (straight line) of a stop.
    c = boundary.centroid
    proj = LocalProjection(c.x, c.y)
    plon, plat, ppop = population_points(boundary)
    px, py = proj.xy(plon, plat)
    tree_pts = np.c_[px, py]
    area_pop = float(ppop.sum())

    def covered(stop_ids):
        st = stops.loc[list(stop_ids)]
        sx, sy = proj.xy(st.stop_lon.values, st.stop_lat.values)
        d, _ = cKDTree(np.c_[sx, sy]).query(tree_pts, k=1)
        return float(ppop[d <= CATCHMENT_M].sum())

    # Only stops inside the study area count towards its catchment.
    from shapely import contains_xy
    sx, sy = stops.stop_lon.values, stops.stop_lat.values
    stops["in_area"] = contains_xy(boundary, sx, sy)
    in_area = set(stops.index[stops.in_area])

    rows = []
    for net in sorted(r.network_name.unique()):
        ids = [i for i in in_area if net in stop_net.get(i, [])]
        rows.append({"network": net, "stops_in_area": len(ids), "population_within_500m": covered(ids)})
    all_cov = covered(in_area)
    rows.append({"network": "All networks in scope", "stops_in_area": len(in_area),
                 "population_within_500m": all_cov})
    catch = pd.DataFrame(rows)
    catch["share_of_area_population_pct"] = (100 * catch.population_within_500m / area_pop).round(1)
    catch["population_within_500m"] = catch.population_within_500m.round(-2).astype(int)

    systems = routes.groupby("network_name").agg(
        routes=("route_id", "count"),
        women_only_routes=("women_only", "sum"),
        total_route_km=("length_km", "sum"),
        median_route_km=("length_km", "median"),
        median_stop_spacing_m=("median_stop_spacing_m", "median"),
        routes_with_timetable=("weekday_departures", lambda x: int(x.notna().sum())),
    ).reset_index()
    systems["stop_locations"] = systems.network_name.map(
        lambda n: stops[[n in stop_net.get(i, []) for i in stops.index]]["loc"].nunique())
    systems["total_route_km"] = systems.total_route_km.round(1)
    systems["median_route_km"] = systems.median_route_km.round(1)
    systems["route_km_distinct_alignments"] = systems.network_name.map(
        routes.drop_duplicates("alignment_group").groupby("network_name").length_km.sum().round(1))
    sharing = stops.drop_duplicates("loc").n_routes.value_counts().sort_index() \
        .rename_axis("routes_at_location").reset_index(name="stop_locations")
    sharing.to_csv(OUT / f"stop_sharing_{key}.csv", index=False)

    all_gaps = sum(geo.gaps_m.tolist(), [])
    locs = stops.drop_duplicates("loc")
    lead = routes.drop_duplicates("alignment_group")
    summary = {
        "city": cfg["title"],
        "study_area": cfg["area_name"],
        "area_population_kontur": int(round(area_pop, -3)),
        "routes": len(routes),
        "distinct_alignments": int(routes.alignment_group.nunique()),
        "networks": r.network_name.nunique(),
        "stop_records": len(stops),
        "stop_locations": len(locs),
        "stop_records_outside_area": int((~stops.in_area).sum()),
        "total_route_km": round(float(routes.length_km.sum()), 1),
        "route_km_distinct_alignments": round(float(lead.length_km.sum()), 1),
        "routes_with_straight_line_length": int((routes.length_method != "feed shape").sum()),
        "median_stop_spacing_m": round(float(np.median(all_gaps)), 0) if all_gaps else np.nan,
        "stop_locations_2plus_routes_pct": round(100 * float((locs.n_routes >= 2).mean()), 1),
        "max_routes_at_one_location": int(locs.n_routes.max()),
        "population_within_500m": int(catch.iloc[-1].population_within_500m),
        "share_within_500m_pct": float(catch.iloc[-1].share_of_area_population_pct),
        "routes_with_timetable": int(routes.weekday_departures.notna().sum()),
        "routes_with_stated_headway": int(routes.stated_headway_min.notna().sum()),
        "women_only_routes": int(routes.women_only.sum()),
        "excluded_routes": len(excluded),
    }

    routes.to_csv(OUT / f"routes_{key}.csv", index=False)
    systems.to_csv(OUT / f"systems_{key}.csv", index=False)
    catch.to_csv(OUT / f"catchment_{key}.csv", index=False)
    excluded.assign(city=cfg["title"]).to_csv(OUT / f"excluded_{key}.csv", index=False)

    # Geometry for the map step only (kept outside the published outputs).
    work = OUT.parent / "build"
    work.mkdir(exist_ok=True)
    stops_out = stops.reset_index()
    stops_out["networks"] = stops_out.stop_id.map(stop_net)
    json.dump({
        "boundary": boundary.__geo_interface__,
        "patterns": geo.assign(from_stops=geo.length_method != "feed shape")[
            ["route_id", "direction_id", "coords", "women_only_pattern", "from_stops"]]
            .merge(routes[["route_id", "route_short_name", "network_name"]], on="route_id")
            .to_dict("records"),
        "stops": stops_out[["stop_lon", "stop_lat", "n_routes", "in_area", "networks"]].to_dict("records"),
        "pop_cells": [[c, round(v, 1)] for c, v in geo_mod.LAST_PARENTS],
    }, open(work / f"geo_{key}.json", "w"), default=float)
    return summary


def fares_in_feed(feed):
    """Single-journey fares the feed attaches to in-scope networks, if any."""
    import io
    import zipfile
    from config import SCOPE, SOURCES
    z = zipfile.ZipFile(SOURCES["pakbus_gtfs"]["file"])
    rules = pd.read_csv(io.BytesIO(z.read("fare_leg_rules.txt")))
    prods = pd.read_csv(io.BytesIO(z.read("fare_products.txt")))
    r = feed["routes"].merge(feed["route_networks"], on="route_id").merge(feed["networks"], on="network_id")
    rows = []
    for city, rule in SCOPE.items():
        rr = r[r.agency_id.isin(rule["agency_ids"])]
        if rule["desc_city"]:
            rr = rr[rr.route_desc.str.contains(rf"\b{rule['desc_city']}\.", regex=True)]
        for net, g in rr.groupby("network_name"):
            f = rules[rules.network_id.isin(g.network_id)].merge(prods, on="fare_product_id")
            rows.append({"city": CITIES[city]["title"], "network": net,
                         "fare_pkr": ", ".join(sorted({f"{a:.0f}" for a in f.amount})) or "not in feed"})
    return pd.DataFrame(rows)


def main():
    feed = read_feed()
    OUT.mkdir(exist_ok=True)
    summaries = [analyse_city(feed, k) for k in CITIES]
    pd.DataFrame(summaries).to_csv(OUT / "city_summary.csv", index=False)
    fares_in_feed(feed).to_csv(OUT / "fares_in_feed.csv", index=False)
    ex = pd.concat([pd.read_csv(OUT / f"excluded_{k}.csv") for k in CITIES])
    ex.to_csv(OUT / "excluded_routes.csv", index=False)
    for k in CITIES:
        (OUT / f"excluded_{k}.csv").unlink()
    return summaries


if __name__ == "__main__":
    for s in main():
        print(s)
