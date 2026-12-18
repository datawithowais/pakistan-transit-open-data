# Public transport in Peshawar, Karachi and Islamabad: what open data shows

Analysis by [Muhammad Owais, transportation data scientist](https://www.linkedin.com/in/muhammad-owais-data-scientist/) · [GitHub](https://github.com/datawithowais)

Site: https://datawithowais.github.io/pakistan-transit-open-data/

This project uses openly downloadable data to describe the bus rapid transit and bus
networks in three Pakistani cities: how many routes and stops there are, how often buses
run where the data says so, and how many people live within 500 m of a stop. It is an
independent analysis of public data and is not affiliated with any transit agency.

## Scope

| City | Services included | Study area |
|---|---|---|
| Peshawar | Peshawar BRT routes listed under TransPeshawar | Peshawar District |
| Karachi | Routes listed under the Sindh Mass Transit Authority agency entry for Karachi: People's Bus Service and the routes the feed groups as Karachi Breeze (Green Line, Orange Line, 3-Exp, 4-PB) | Karachi Division |
| Islamabad | Routes listed under the Capital Development Authority whose stops all lie inside Islamabad Capital Territory (250 m tolerance for boundary roads) | Islamabad Capital Territory |

Every other agency in the feed is dropped when the feed is loaded (`src/feed.py`). Four
Capital Development Authority routes with stops outside the territory are listed in
`output/excluded_routes.csv`. Agency names are the feed's own; the analysis does not
confirm which public body operates each line.

## Data

| Source | Use | Licence |
|---|---|---|
| [PakBus GTFS feed](https://pakbus.app/data), catalogued as `mdb-3638` in the [Mobility Database](https://mobilitydatabase.org) | Routes, stops, shapes, timetables, route descriptions, fares | No open licence named. Non-commercial use allowed by the publisher's data-use terms. Not redistributed here. |
| [Kontur Population: Pakistan](https://data.humdata.org/dataset/kontur-population-pakistan), release 2026-12-01 | Population for walking catchments | CC BY 4.0 |
| [Kontur Boundaries: Pakistan](https://data.humdata.org/dataset/kontur-boundaries-pakistan), release 2026-12-01 | Karachi Division and Islamabad Capital Territory | ODbL 1.0, © OpenStreetMap contributors |
| OpenStreetMap relation 16487010 via the Overpass API | Peshawar District | ODbL 1.0, © OpenStreetMap contributors |

Download dates and SHA-256 checksums are in `output/data_sources.csv`.

The search for data covered the Mobility Database catalogue, the Humanitarian Data
Exchange and web searches for operator feeds. No official operator GTFS feed with an open
licence was found for these cities. WorldPop was the first choice for population, but its
server could not be reached during the work, so Kontur was used.

## Method

1. **Scope.** Load the feed, keep only in-scope agencies and cities, and apply the
   Islamabad boundary rule.
2. **Routes and stops.** Route length from the feed's shape where available, otherwise
   straight lines between consecutive stops (flagged in the CSV). Stop spacing is the
   straight-line distance between consecutive stops. Stop records within 60 m are merged
   into one stop location before counting how many routes use a stop.
3. **Duplicate alignments.** Routes whose stop-location sets overlap by 80 percent or more
   (Jaccard) count as one alignment for distinct route-km.
4. **Service.** Where the feed has trips, weekday departures are taken from the first stop
   of each trip in the busier direction; the headway is the median gap between departures
   from 07:00 to 10:00. For Peshawar, which has no trips in the feed, the stated frequency
   and hours are read from each route description.
5. **Catchment.** Each Kontur hexagon (H3 resolution 8, about 0.74 km²) is split evenly into
   its 49 resolution-10 children. Population whose child centre is within 500 m (straight
   line) of a stop inside the study area is counted.

## Outputs

`output/`:

- `city_summary.csv`: headline numbers per city
- `routes_<city>.csv`: one row per route (length, stops, spacing, frequency, method flags)
- `systems_<city>.csv`: one row per network in the feed
- `catchment_<city>.csv`: population within 500 m by network
- `stop_sharing_<city>.csv`: how many stop locations are served by 1, 2, 3... routes
- `departures_by_hour_<city>.csv`: weekday departures per hour (routes with timetables)
- `fares_in_feed.csv`, `excluded_routes.csv`, `data_sources.csv`

`docs/` holds the static site (GitHub Pages, served from `/docs`): `index.html`,
`peshawar.html`, `karachi.html`, `islamabad.html`, maps and charts in `docs/img/`,
`sitemap.xml` and `robots.txt`. Every number on the pages is read from `output/` when the
site is built.

Stop coordinates from the feed are not exported; only aggregates are published.

## Run it

```
pip install -r requirements.txt
set PTOD_RAW=D:\portfolio-data\pakistan\raw   # where raw downloads go (optional)
cd src
python run_all.py
```

`download.py` fetches any missing raw file and records its date and checksum. Re-running
on a later date uses whatever the sources publish then, so numbers can change.

## Limits

- One unofficial feed is the only source for routes, stops and timetables. It has not
  been checked against agency records.
- Timetables exist for 2 of 20 Karachi routes, 15 of 18 Islamabad routes and none of the
  Peshawar routes. Peshawar frequencies are the approximate values stated in the feed.
- Catchments use straight-line distance; walking distance along streets is longer.
- Kontur population is a modelled estimate, spread evenly inside each hexagon.
- OpenStreetMap shows routes and stops, not timetables, and was used here only for a
  boundary.

## Licence

Code: MIT (see `LICENSE`). Data and derived outputs keep the licences listed above;
see the note at the end of `LICENSE`.
