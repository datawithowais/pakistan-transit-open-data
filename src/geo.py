"""Small geometry helpers: boundaries, a local metric projection, population."""
import json
import math
import sqlite3
import struct

import h3
import numpy as np
from shapely import wkb
from shapely.geometry import LineString, MultiPolygon, Point
from shapely.ops import linemerge, polygonize, transform, unary_union

from config import RAW

EARTH_R = 6371008.8


def _gpkg_geom(blob):
    """Strip the GeoPackage header and return a shapely geometry."""
    flags = blob[3]
    env = (flags >> 1) & 0b111
    env_len = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[env]
    return wkb.loads(bytes(blob[8 + env_len:]))


def load_boundary(spec):
    kind, ref = spec
    if kind == "kontur":
        con = sqlite3.connect(RAW / "boundaries" / "kontur_boundaries_PK_20261201.gpkg")
        row = con.execute("select geom from boundaries where name_en = ?", (ref,)).fetchone()
        return _gpkg_geom(row[0])
    if kind == "osm":
        data = json.loads(open(ref, encoding="utf-8").read())
        rel = data["elements"][0]
        lines = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
                 for m in rel["members"] if m["type"] == "way" and m.get("role") == "outer"]
        polys = list(polygonize(linemerge(lines)))
        return unary_union(polys) if len(polys) > 1 else polys[0]
    raise ValueError(kind)


class LocalProjection:
    """Equirectangular projection around a city centre, in metres.

    Distortion is well under 1 percent across a city, which is enough for
    stop spacing and 500 m catchments.
    """

    def __init__(self, lon0, lat0):
        self.lon0, self.lat0 = lon0, lat0
        self.kx = math.cos(math.radians(lat0)) * EARTH_R * math.pi / 180
        self.ky = EARTH_R * math.pi / 180

    def xy(self, lon, lat):
        return (np.asarray(lon) - self.lon0) * self.kx, (np.asarray(lat) - self.lat0) * self.ky

    def geom(self, g):
        return transform(lambda x, y, z=None: self.xy(x, y), g)


def haversine_m(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_R * np.arcsin(np.sqrt(a))


def line_length_m(lats, lons):
    lats, lons = np.asarray(lats, float), np.asarray(lons, float)
    if len(lats) < 2:
        return 0.0
    return float(haversine_m(lats[:-1], lons[:-1], lats[1:], lons[1:]).sum())


_POP = None
LAST_PARENTS = []


def population_cells():
    """All Kontur resolution-8 cells for Pakistan: h3 index, lat, lon, population."""
    global _POP
    if _POP is None:
        con = sqlite3.connect(RAW / "kontur" / "kontur_population_PK_20261201.gpkg")
        rows = con.execute("select h3, population from population").fetchall()
        cells = [r[0] for r in rows]
        pop = np.array([r[1] for r in rows], float)
        ll = np.array([h3.cell_to_latlng(c) for c in cells])
        _POP = (cells, ll[:, 0], ll[:, 1], pop)
    return _POP


def population_points(boundary, child_res=10):
    """Population inside a boundary, spread evenly over finer H3 child cells.

    Kontur cells are about 0.74 km2. To measure a 500 m catchment with less
    rounding, each cell's population is split equally over its resolution-10
    children (about 0.015 km2 each). Returns lon, lat, population arrays for
    the children whose parent centre lies inside the boundary.
    """
    cells, lat, lon, pop = population_cells()
    minx, miny, maxx, maxy = boundary.bounds
    box = (lon >= minx) & (lon <= maxx) & (lat >= miny) & (lat <= maxy)
    from shapely import contains_xy
    inside = np.zeros(len(cells), bool)
    idx = np.where(box)[0]
    inside[idx] = contains_xy(boundary, lon[idx], lat[idx])
    out_lat, out_lon, out_pop = [], [], []
    global LAST_PARENTS
    LAST_PARENTS = [(cells[i], float(pop[i])) for i in np.where(inside)[0]]
    for i in np.where(inside)[0]:
        kids = h3.cell_to_children(cells[i], child_res)
        share = pop[i] / len(kids)
        for k in kids:
            la, lo = h3.cell_to_latlng(k)
            out_lat.append(la)
            out_lon.append(lo)
            out_pop.append(share)
    return np.array(out_lon), np.array(out_lat), np.array(out_pop)
