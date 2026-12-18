"""Paths, sources and scope rules for the analysis.

Raw downloads live outside the repository (they are large and some of them
carry their own reuse terms). Set the PTOD_RAW environment variable to change
where they are kept.
"""
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("PTOD_RAW", r"D:\portfolio-data\pakistan\raw"))
OUT = REPO / "output"
DOCS = REPO / "docs"
IMG = DOCS / "img"

SITE_URL = "https://datawithowais.github.io/pakistan-transit-open-data/"
AUTHOR = "Muhammad Owais"
AUTHOR_ROLE = "transportation data scientist"
LINKEDIN = "https://www.linkedin.com/in/muhammad-owais-data-scientist/"
GITHUB = "https://github.com/datawithowais"
REPO_URL = "https://github.com/datawithowais/pakistan-transit-open-data"

USER_AGENT = "pakistan-transit-open-data/0.1 (open data portfolio analysis)"
OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

# Each source: local file, download URL, licence text used on the site.
SOURCES = {
    "pakbus_gtfs": {
        "file": RAW / "pakbus" / "pakbus.zip",
        "url": "https://pakbus.app/gtfs/pakbus.zip",
        "name": "PakBus GTFS feed (catalogued in the Mobility Database as mdb-3638)",
        "publisher": "PakBus (https://pakbus.app/data)",
        "licence": "No open licence named. The publisher's data-use terms allow "
                   "non-commercial use; revenue-generating use needs the publisher's "
                   "permission. The raw feed is not redistributed in this repository.",
    },
    "mdb_catalog": {
        "file": RAW / "mdb_catalog.csv",
        "url": "https://files.mobilitydatabase.org/feeds_v2.csv",
        "name": "Mobility Database feed catalogue",
        "publisher": "MobilityData",
        "licence": "Catalogue metadata published openly by MobilityData",
    },
    "kontur_population": {
        "file": RAW / "kontur" / "kontur_population_PK_20261201.gpkg.gz",
        "url": "https://geodata-eu-central-1-kontur-public.s3.amazonaws.com/"
               "kontur_datasets/kontur_population_PK_20261201.gpkg.gz",
        "name": "Kontur Population: Pakistan, release 2026-12-01 (H3 hexagons, resolution 8)",
        "publisher": "Kontur, via the Humanitarian Data Exchange",
        "licence": "CC BY 4.0",
    },
    "kontur_boundaries": {
        "file": RAW / "boundaries" / "kontur_boundaries_PK_20261201.gpkg.gz",
        "url": "https://geodata-eu-central-1-kontur-public.s3.amazonaws.com/"
               "kontur_datasets/kontur_boundaries_PK_20261201.gpkg.gz",
        "name": "Kontur Boundaries: Pakistan, release 2026-12-01 (derived from OpenStreetMap)",
        "publisher": "Kontur, via the Humanitarian Data Exchange",
        "licence": "ODbL 1.0, © OpenStreetMap contributors",
    },
    "osm_peshawar_district": {
        "file": RAW / "osm" / "boundary_16487010.json",
        "url": "Overpass API: rel(16487010);out geom;",
        "name": "OpenStreetMap boundary relation 16487010 (Peshawar District)",
        "publisher": "OpenStreetMap contributors, via the Overpass API",
        "licence": "ODbL 1.0, © OpenStreetMap contributors",
    },
}

# City scope. Study areas are administrative boundaries from OpenStreetMap.
CITIES = {
    "peshawar": {
        "title": "Peshawar",
        "area_name": "Peshawar District",
        "boundary": ("osm", RAW / "osm" / "boundary_16487010.json"),
    },
    "karachi": {
        "title": "Karachi",
        "area_name": "Karachi Division",
        "boundary": ("kontur", "Karachi Division"),
    },
    "islamabad": {
        "title": "Islamabad",
        "area_name": "Islamabad Capital Territory",
        "boundary": ("kontur", "Islamabad Capital Territory"),
    },
}

# Agencies in scope, as named in the feed's agency.txt, and the city text the
# feed puts in route_desc. Anything else in the feed is dropped on load.
SCOPE = {
    "peshawar": {"agency_ids": ["transpeshawar"], "desc_city": "Peshawar"},
    "karachi": {"agency_ids": ["smta"], "desc_city": "Karachi"},
    "islamabad": {"agency_ids": ["cda"], "desc_city": None},
}

# Islamabad rule: a route listed under the Capital Development Authority is
# kept only if every stop it serves lies inside Islamabad Capital Territory
# (with a small tolerance for stops on boundary roads).
ICT_TOLERANCE_M = 250

CATCHMENT_M = 500
