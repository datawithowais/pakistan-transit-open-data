"""Static maps and charts (PNG) for the site."""
import heapq
import json

import h3

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.colors import PowerNorm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from config import CITIES, IMG, OUT  # noqa: E402

SERIES = ["#257de0", "#f47230", "#00b894"]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e5e5e5"
POP_CMAP = LinearSegmentedColormap.from_list("pop", ["#f7f7f7", "#c9c9c9", "#7a7a7a"])

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT,
    "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
})

ATTRIB = ("Routes and stops: PakBus GTFS feed. Population: Kontur (CC BY 4.0). "
          "Boundary: © OpenStreetMap contributors (ODbL).")


def network_colours(key):
    nets = pd.read_csv(OUT / f"systems_{key}.csv").sort_values("routes").network_name.tolist()
    return {n: SERIES[i] for i, n in enumerate(nets)}


def city_map(key):
    g = json.load(open(OUT.parent / "build" / f"geo_{key}.json"))
    cols = network_colours(key)
    stops = pd.DataFrame(g["stops"])
    lons = [c[0] for pat in g["patterns"] for c in pat["coords"]]
    lats = [c[1] for pat in g["patterns"] for c in pat["coords"]]
    pad = 0.03
    x0, x1, y0, y1 = min(lons) - pad, max(lons) + pad, min(lats) - pad, max(lats) + pad
    aspect = 1 / np.cos(np.radians((y0 + y1) / 2))

    fig, ax = plt.subplots(figsize=(9, 9 * (y1 - y0) * aspect / (x1 - x0) * 0.9 + 0.8), dpi=150)
    cells = [(c, v) for c, v in g["pop_cells"] if v > 0]
    polys = [[(lo, la) for la, lo in h3.cell_to_boundary(c)] for c, _ in cells]
    vals = np.array([v for _, v in cells])
    pc = PolyCollection(polys, array=vals, cmap=POP_CMAP, linewidths=0, zorder=1,
                        norm=PowerNorm(0.5, vmin=0, vmax=np.percentile(vals, 99)))
    ax.add_collection(pc)
    _draw_boundary(ax, g["boundary"])
    graph = _stop_graph(g["patterns"])
    for pat in sorted(g["patterns"], key=lambda p: p["network_name"]):
        xy = np.array(_snap_chords(pat, graph))
        if len(xy) > 1:
            ax.plot(xy[:, 0], xy[:, 1], color=cols[pat["network_name"]], lw=1.6, alpha=0.85,
                    solid_capstyle="round", zorder=3)
    ax.scatter(stops.stop_lon, stops.stop_lat, s=9, c="white", edgecolors=TEXT, linewidths=0.6, zorder=4)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect(aspect)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    handles = [Line2D([0], [0], color=c, lw=2.5, label=n) for n, c in cols.items()]
    handles.append(Line2D([0], [0], marker="o", color="none", markerfacecolor="white",
                          markeredgecolor=TEXT, label="Stop"))
    handles.append(Line2D([0], [0], color="#9a9a9a", lw=6, alpha=0.6, label="Population (darker = more people)"))
    ax.legend(handles=handles, loc="upper left", frameon=True, framealpha=0.92, edgecolor=GRID, fontsize=9)
    _scalebar(ax, x0, x1, y0, y1)
    fig.text(0.01, 0.01, ATTRIB, fontsize=7, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(IMG / f"map_{key}.png", facecolor="white")
    plt.close(fig)


def _key(pt):
    return (round(pt[0], 5), round(pt[1], 5))


def _dist(a, b):
    return np.hypot((a[0] - b[0]) * np.cos(np.radians(a[1])), a[1] - b[1])


def _stop_graph(patterns):
    """Graph of consecutive stops, built only from patterns drawn from stops."""
    graph = {}
    for pat in patterns:
        if not pat.get("from_stops"):
            continue
        pts = [_key(p) for p in pat["coords"]]
        for a, b in zip(pts[:-1], pts[1:]):
            graph.setdefault(a, {})[b] = _dist(a, b)
            graph.setdefault(b, {})[a] = _dist(a, b)
    return graph


def _path(graph, a, b, direct):
    """Shortest path from a to b avoiding the direct edge, if it is not much longer."""
    best, prev, heap = {a: 0.0}, {}, [(0.0, a)]
    while heap:
        d, u = heapq.heappop(heap)
        if u == b:
            break
        if d > best.get(u, 1e9) or d > direct * 1.25:
            continue
        for v, w in graph.get(u, {}).items():
            if (u, v) in ((a, b), (b, a)):
                continue
            if d + w < best.get(v, 1e9):
                best[v], prev[v] = d + w, u
                heapq.heappush(heap, (d + w, v))
    if b not in prev or best[b] > direct * 1.25:
        return None
    out = [b]
    while out[-1] != a:
        out.append(prev[out[-1]])
    return out[::-1]


def _snap_chords(pat, graph):
    """For drawing only: an express route drawn stop to stop would cut across
    blocks, so each skipped section follows the stops of other routes on the
    same street when such a path exists."""
    pts = [_key(p) for p in pat["coords"]]
    if not pat.get("from_stops") or len(pts) < 2:
        return pat["coords"]
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        p = _path(graph, a, b, _dist(a, b))
        out.extend(p[1:] if p else [b])
    return out


def _draw_boundary(ax, gj):
    polys = gj["coordinates"] if gj["type"] == "MultiPolygon" else [gj["coordinates"]]
    for poly in polys:
        ring = np.array(poly[0])
        ax.plot(ring[:, 0], ring[:, 1], color=TEXT2, lw=0.8, ls=(0, (4, 3)), zorder=2)


def _scalebar(ax, x0, x1, y0, y1):
    km = 5
    deg = km / (111.32 * np.cos(np.radians((y0 + y1) / 2)))
    bx, by = x1 - (x1 - x0) * 0.05 - deg, y0 + (y1 - y0) * 0.04
    ax.plot([bx, bx + deg], [by, by], color=TEXT, lw=2, zorder=5)
    ax.text(bx + deg / 2, by + (y1 - y0) * 0.012, f"{km} km", ha="center", fontsize=8, color=TEXT)


def bar_chart(key, df, value, label, title, xlabel, fname, fmt="{:.0f}"):
    cols = network_colours(key)
    df = df.sort_values(value)
    fig, ax = plt.subplots(figsize=(8, 0.32 * len(df) + 1.2), dpi=150)
    ax.barh(df[label], df[value], color=[cols[n] for n in df.network_name], height=0.62)
    for y, v in enumerate(df[value]):
        ax.text(v, y, " " + fmt.format(v), va="center", fontsize=8, color=TEXT)
    ax.set_xlabel(xlabel)
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, color=TEXT)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0, labelsize=8)
    if len(cols) > 1:
        ax.legend(handles=[Line2D([0], [0], color=c, lw=6, label=n) for n, c in cols.items()],
                  loc="lower right", frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(IMG / fname, facecolor="white")
    plt.close(fig)


def hourly_chart(key, route_names, fname, title):
    path = OUT / f"departures_by_hour_{key}.csv"
    h = pd.read_csv(path)
    cols = network_colours(key)
    fig, ax = plt.subplots(figsize=(8, 3.4), dpi=150)
    for i, name in enumerate(route_names):
        d = h[h.route_long_name == name].set_index("hour").departures.reindex(range(5, 24), fill_value=0)
        colour = [SERIES[0], SERIES[2]][i % 2] if len(route_names) > 1 else cols[h[h.route_long_name == name].network_name.iloc[0]]
        short = h[h.route_long_name == name].route_short_name.iloc[0]
        ax.step(d.index, d.values, where="post", color=colour, lw=2, label=f"{short}  {name}")
    ax.set_xlabel("Hour of day (first stop, busier direction, weekday)")
    ax.set_ylabel("Departures per hour")
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, color=TEXT)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_xticks(range(5, 24, 2))
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(IMG / fname, facecolor="white")
    plt.close(fig)


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    for key in CITIES:
        city_map(key)

    pr = pd.read_csv(OUT / "routes_peshawar.csv")
    pr["label"] = pr.route_short_name + "  " + pr.route_long_name
    bar_chart("peshawar", pr, "stated_headway_min", "label",
              "Peshawar BRT: stated time between buses, by route",
              "Minutes between buses (as stated in the feed's route description)",
              "chart_peshawar_headway.png")

    kr = pd.read_csv(OUT / "routes_karachi.csv")
    kr["label"] = kr.route_short_name.astype(str) + "  " + kr.route_long_name.str.replace("Pink Bus (women only): ", "Women only: ", regex=False)
    bar_chart("karachi", kr, "length_km", "label", "Karachi: route length in the feed",
              "Kilometres", "chart_karachi_length.png", fmt="{:.1f}")
    hourly_chart("karachi", ["Green Line", "Abdullah Chowk to Numaish"], "chart_karachi_hourly.png",
                 "Karachi: weekday departures per hour, routes with a timetable in the feed")

    ir = pd.read_csv(OUT / "routes_islamabad.csv")
    ir = ir[ir.median_headway_07_10_min.notna()].copy()
    ir["label"] = ir.route_short_name + "  " + ir.route_long_name
    bar_chart("islamabad", ir, "median_headway_07_10_min", "label",
              "Islamabad: minutes between departures, weekday 07:00 to 10:00",
              "Median minutes between departures (feed timetable)", "chart_islamabad_headway.png")


if __name__ == "__main__":
    main()
