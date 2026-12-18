"""Build the static site in docs/ from the CSV outputs.

Every number on the pages is read from output/*.csv at build time.
"""
import datetime as dt
import html

import pandas as pd

from config import AUTHOR, AUTHOR_ROLE, CITIES, DOCS, GITHUB, LINKEDIN, OUT, REPO_URL, SITE_URL

TODAY = dt.date.today().isoformat()
SUMMARY = pd.read_csv(OUT / "city_summary.csv").set_index("city")
SOURCES = pd.read_csv(OUT / "data_sources.csv").set_index("source_id")
FARES = pd.read_csv(OUT / "fares_in_feed.csv")
EXCLUDED = pd.read_csv(OUT / "excluded_routes.csv")


def n(x, d=0):
    """Format a number with thousands separators."""
    return f"{x:,.{d}f}"


def ppl(x):
    """People counts: millions to two decimals, otherwise nearest thousand."""
    return f"{x / 1e6:.2f} million" if x >= 1e6 else f"{round(x, -3):,.0f}"


def e(s):
    return html.escape(str(s))


def head(title, desc, path, image):
    url = SITE_URL + path
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="author" content="{AUTHOR}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE_URL}{image}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><nav>
<a href="index.html">Overview</a><a href="peshawar.html">Peshawar</a><a href="karachi.html">Karachi</a><a href="islamabad.html">Islamabad CDA Metro</a>
</nav></header>
<main>
"""


AUTHOR_LINE = (f'<p class="byline">Analysis by <a href="{LINKEDIN}">{AUTHOR}, {AUTHOR_ROLE}</a> '
               f'&middot; <a href="{GITHUB}">GitHub</a> &middot; data downloaded {SOURCES.loc["pakbus_gtfs", "downloaded_on"]}</p>')


def foot():
    return f"""</main>
<footer>
<p>Analysis by <a href="{LINKEDIN}">{AUTHOR}, {AUTHOR_ROLE}</a> &middot; <a href="{GITHUB}">github.com/datawithowais</a> &middot; <a href="{REPO_URL}">Code and CSV outputs</a></p>
<p>Code: MIT licence. Population: Kontur, CC BY 4.0. Boundaries: &copy; OpenStreetMap contributors, ODbL 1.0. Route and stop data: PakBus GTFS feed, used under its non-commercial data-use terms. This is an independent analysis of public data and is not affiliated with any transit agency.</p>
</footer>
</body>
</html>
"""


def tiles(items):
    cells = "".join(f'<div class="tile"><div class="v">{v}</div><div class="k">{k}</div></div>' for k, v in items)
    return f'<section class="tiles">{cells}</section>'


def table(df, cols, headers, num=()):
    th = "".join(f"<th{' class=num' if c in num else ''}>{e(h)}</th>" for c, h in zip(cols, headers))
    rows = []
    for _, r in df.iterrows():
        tds = []
        for c in cols:
            v = r[c]
            if pd.isna(v) or v == "":
                v = "&ndash;"
            elif isinstance(v, float) and v.is_integer():
                v = n(v)
            else:
                v = e(v)
            tds.append(f"<td{' class=num' if c in num else ''}>{v}</td>")
        rows.append("<tr>" + "".join(tds) + "</tr>")
    return f'<div class="tablewrap"><table><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def observations(obs):
    out = ['<section><h2>What the data shows</h2><ol class="obs">']
    for title, body, means in obs:
        out.append(f"<li><h3>{title}</h3><p>{body}</p><p class=\"means\"><strong>What this means:</strong> {means}</p></li>")
    out.append("</ol></section>")
    return "\n".join(out)


def figure(src, alt, caption):
    return f'<figure><img src="img/{src}" alt="{e(alt)}" loading="lazy"><figcaption>{caption}</figcaption></figure>'


def sources_block(extra=""):
    s = SOURCES
    return f"""<section><h2>Data sources and licences</h2>
<ul class="sources">
<li><strong>Routes, stops, timetables:</strong> {e(s.loc['pakbus_gtfs', 'name'])}, published by PakBus at <a href="https://pakbus.app/data">pakbus.app/data</a>, downloaded {s.loc['pakbus_gtfs', 'downloaded_on']}. {e(s.loc['pakbus_gtfs', 'licence'])} Found through the <a href="https://mobilitydatabase.org">Mobility Database</a> catalogue, where the feed is marked as unofficial.</li>
<li><strong>Population:</strong> {e(s.loc['kontur_population', 'name'])}, downloaded {s.loc['kontur_population', 'downloaded_on']}. Licence: CC BY 4.0. Attribution: Kontur.</li>
<li><strong>Study area boundaries:</strong> Kontur Boundaries for Pakistan and OpenStreetMap relation 16487010 via the Overpass API, downloaded {s.loc['kontur_boundaries', 'downloaded_on']}. Licence: ODbL 1.0, &copy; OpenStreetMap contributors.</li>
{extra}
</ul>
<p>File names, URLs and SHA-256 checksums are in <a href="{REPO_URL}/blob/main/output/data_sources.csv">output/data_sources.csv</a>.</p>
</section>"""


COMMON_LIMITS = """<li>The route and stop data come from a single unofficial feed compiled by PakBus. It has not been checked against agency records, and routes or stops may have changed since the download date.</li>
<li>The walking catchment uses straight-line distance of 500 m, not distance along streets. Real walking distances are longer, so the true number of people within a 500 m walk is lower.</li>
<li>Kontur population is a modelled estimate on hexagons of about 0.74 km&sup2;. Each hexagon's population is spread evenly over 49 smaller hexagons to measure the catchment, which assumes people are evenly spread inside each hexagon.</li>
<li>A stop location joins stop records within 60 m of each other, which merges stops on opposite sides of a road. Counts of stop locations are therefore lower than counts of stop records in the feed.</li>"""


def page_peshawar():
    s = SUMMARY.loc["Peshawar"]
    r = pd.read_csv(OUT / "routes_peshawar.csv")
    sh = pd.read_csv(OUT / "stop_sharing_peshawar.csv")
    n6 = int((r.stated_headway_min == 6).sum())
    exp = r[r.route_short_name.str.startswith("ER")]
    drt = r[r.route_short_name.str.startswith("DR")]
    trunk = r[r.route_long_name == "Chamkani to Karkhano"]
    trunk_bph = int((60 / trunk.stated_headway_min).sum())
    late = r[r.stated_last >= "22:00"]
    early_close = r[r.stated_last < "20:00"]
    multi = int(sh.loc[sh.routes_at_location >= 2, "stop_locations"].sum())
    title = "Peshawar public transport: open data analysis | Muhammad Owais, transportation data scientist"
    desc = (f"Open data look at the Peshawar BRT network: {int(s.routes)} routes, {int(s.stop_locations)} stops, "
            f"stated frequencies and how many people live within 500 m of a stop.")
    obs = [
        ("Frequent service is concentrated on the main corridor",
         f"{n6} of the {int(s.routes)} routes have a stated frequency of about every 6 minutes. Two of them, "
         f"{' and '.join(trunk.route_short_name)}, run the full Chamkani to Karkhano corridor, so the corridor has "
         f"a stated combined frequency of about {trunk_bph} buses an hour before counting the routes that share part of it.",
         "Most riders on the corridor should not need a timetable. Waiting time matters more for the branch routes, which run every 10 to 15 minutes."),
        ("Express routes stop far less often",
         f"The three express routes ({', '.join(exp.route_short_name)}) have a median gap between stops of "
         f"{n(exp.median_stop_spacing_m.min())} to {n(exp.median_stop_spacing_m.max())} m. The direct routes "
         f"({', '.join(drt.route_short_name)}) stop every {n(drt.median_stop_spacing_m.min())} to {n(drt.median_stop_spacing_m.max())} m.",
         "The network offers two clear products: fast trips across the city and local coverage. Journey planners should show both, so riders can pick the faster one."),
        ("Service hours differ by route",
         f"{len(late)} routes are stated to run until 22:00. {len(early_close)} routes stop before 20:00: "
         + ", ".join(f"{x.route_short_name} at {x.stated_last}" for x in early_close.sort_values("stated_last").itertuples()) + ".",
         "Evening riders depend on a smaller set of routes. Clear evening service information at stations would help people plan the trip home."),
        ("A modest share of the district lives next to a stop",
         f"About {ppl(s.population_within_500m)} people, {s.share_within_500m_pct:.1f}% of the estimated {ppl(s.area_population_kontur)} "
         f"people in Peshawar District, live within 500 m (straight line) of a stop in the feed. The district includes large rural areas, so the share for the urban area alone would be higher.",
         "The BRT stations reach a dense strip of the city. Extending direct routes into neighbourhoods with many people but no stop is the clearest way to widen that reach."),
        ("Transfers are built into the network",
         f"{multi} of the {int(s.stop_locations)} stop locations ({s.stop_locations_2plus_routes_pct:.1f}%) are served by two or more routes, "
         f"and the busiest location is served by {int(s.max_routes_at_one_location)}.",
         "These shared stops are where clear signs, maps and real-time information give the most value per rider."),
    ]
    rt = r.assign(span=r.stated_first + " to " + r.stated_last)
    body = [head(title, desc, "peshawar.html", "img/map_peshawar.png"),
            "<h1>Peshawar public transport: what open data shows</h1>", AUTHOR_LINE,
            f"<p class=lede>This page looks at the Peshawar BRT routes listed under TransPeshawar in an openly downloadable GTFS feed. "
            f"It counts routes and stops, reads the stated frequency of each route, and estimates how many people live within 500 m of a stop.</p>",
            tiles([("BRT routes in the feed", int(s.routes)), ("Stop locations", int(s.stop_locations)),
                   ("Routes stated every 6 min", n6),
                   ("Median gap between stops", f"{n(s.median_stop_spacing_m)} m"),
                   ("People within 500 m of a stop", ppl(s.population_within_500m)),
                   ("Share of district population", f"{s.share_within_500m_pct:.1f}%")]),
            figure("map_peshawar.png", "Map of Peshawar BRT routes and stops over population density",
                   "Peshawar BRT routes and stops in the feed, over estimated population. The feed has no route shapes for Peshawar, so lines join stops; where an express route skips stops, the line follows the stops of other routes on the same street."),
            observations(obs),
            figure("chart_peshawar_headway.png", "Bar chart of stated minutes between buses for each Peshawar BRT route",
                   "Stated frequency from the route descriptions in the feed. These are approximate values, not a timetable."),
            "<section><h2>Routes</h2>",
            table(rt, ["route_short_name", "route_long_name", "stated_headway_min", "span", "unique_stops", "median_stop_spacing_m", "length_km"],
                  ["Route", "Name", "Every (min)", "Stated hours", "Stops", "Median stop gap (m)", "Length (km)*"],
                  num={"stated_headway_min", "unique_stops", "median_stop_spacing_m", "length_km"}),
            "<p class=note>* Straight-line distance between consecutive stops, because the feed has no route shapes for Peshawar. Road distance is longer.</p></section>",
            sources_block(),
            f"""<section><h2>Limits</h2><ul>{COMMON_LIMITS}
<li>The feed has no timetable for Peshawar. Frequencies and hours come from the text of each route description in the feed ("About every N min"), so they are approximate.</li>
<li>Fares are not in the feed for Peshawar.</li>
<li>Route lengths are straight lines between stops and understate road distance.</li></ul></section>""",
            foot()]
    (DOCS / "peshawar.html").write_text("\n".join(body), encoding="utf-8")


def page_karachi():
    s = SUMMARY.loc["Karachi"]
    r = pd.read_csv(OUT / "routes_karachi.csv")
    sy = pd.read_csv(OUT / "systems_karachi.csv").set_index("network_name")
    c = pd.read_csv(OUT / "catchment_karachi.csv").set_index("network")
    gl = r[r.route_long_name == "Green Line"].iloc[0]
    hb = pd.read_csv(OUT / "departures_by_hour_karachi.csv")
    glh = hb[hb.route_long_name == "Green Line"]
    peak = glh.loc[glh.departures.idxmax()]
    wo = r[r.women_only]
    wo_shared = int(wo.alignment_group.map(r.alignment_group.value_counts()).gt(1).sum())
    pbs = sy.loc["Peoples Bus Service"]
    kb = sy.loc["Karachi Breeze"]
    title = "Karachi public transport: open data analysis | Muhammad Owais, transportation data scientist"
    desc = (f"Open data look at Karachi's Green Line, Orange Line and People's Bus Service: {int(s.routes)} routes, "
            f"{n(s.route_km_distinct_alignments, 1)} km of distinct alignments and the population within 500 m of a stop.")
    obs = [
        ("The People's Bus Service gives most of the reach",
         f"Stops on the {int(pbs.routes)} People's Bus Service routes are within 500 m of about {ppl(c.loc['Peoples Bus Service', 'population_within_500m'])} people "
         f"({c.loc['Peoples Bus Service', 'share_of_area_population_pct']:.1f}% of Karachi Division). Stops on the Karachi Breeze routes reach about "
         f"{ppl(c.loc['Karachi Breeze', 'population_within_500m'])} ({c.loc['Karachi Breeze', 'share_of_area_population_pct']:.1f}%). Together, {s.share_within_500m_pct:.1f}% of the estimated {ppl(s.area_population_kontur)} people live within 500 m of a stop.",
         "The bus routes and the BRT lines do different jobs: buses spread coverage across the city, while the BRT lines offer frequent service on a few corridors. Good links between the two matter more than either alone."),
        ("The Green Line timetable is frequent all day",
         f"The feed's weekday timetable for the Green Line has {n(gl.weekday_departures)} departures in the busier direction, from "
         f"{gl.first_departure} to {gl.last_departure}. The median gap between 07:00 and 10:00 is {n(gl.median_headway_07_10_min)} minutes, "
         f"and the busiest hour ({int(peak.hour):02d}:00) has {int(peak.departures)} departures.",
         "At this frequency riders can turn up and go. Publishing the same detail for other routes would let journey planners treat the network as one system."),
        ("Women-only services mostly follow existing routes",
         f"{len(wo)} routes in the feed are marked as women-only. {'All of them' if wo_shared == len(wo) else str(wo_shared) + ' of them'} serve nearly the same stops as a general route, "
         f"which is why {int(s.routes)} routes reduce to {int(s.distinct_alignments)} distinct alignments and "
         f"{n(s.total_route_km, 1)} route-km reduce to {n(s.route_km_distinct_alignments, 1)} km.",
         "Women riders can use the same stops and route knowledge as everyone else. Showing women-only departures clearly in apps and at stops would make that choice easy."),
        ("Many stops are shared by several routes",
         f"{s.stop_locations_2plus_routes_pct:.1f}% of the {n(s.stop_locations)} stop locations are served by two or more routes, and the busiest is served by {int(s.max_routes_at_one_location)}.",
         "Shared stops are natural places for route maps, shelters and transfer information."),
        ("Timetables are the main data gap",
         f"Only {int(s.routes_with_timetable)} of {int(s.routes)} routes have a timetable in the feed (the Green Line and route 3-Exp). "
         f"The {int(pbs.routes)} People's Bus Service routes and the Orange Line have stops and shapes but no departure times, and the feed lists no fares for Karachi.",
         "An official GTFS feed with timetables would allow frequency, waiting time and access-to-jobs analysis for the whole network, and would feed directly into journey-planning apps."),
    ]
    rt = r.assign(women=r.women_only.map({True: "Yes", False: ""}),
                  route_long_name=r.route_long_name.str.replace("Pink Bus (women only): ", "", regex=False))
    body = [head(title, desc, "karachi.html", "img/map_karachi.png"),
            "<h1>Karachi public transport: what open data shows</h1>", AUTHOR_LINE,
            "<p class=lede>This page looks at the Karachi routes listed under the Sindh Mass Transit Authority agency entry in an openly downloadable GTFS feed: "
            "the People's Bus Service, and the Green Line, Orange Line and two related services grouped by the feed under the name Karachi Breeze. "
            "This page keeps the feed's grouping; it does not establish which public body operates each line.</p>",
            tiles([("Routes in the feed", int(s.routes)), ("Distinct alignments", int(s.distinct_alignments)),
                   ("Km of distinct alignments", n(s.route_km_distinct_alignments, 1)),
                   ("Stop locations", n(s.stop_locations)),
                   ("People within 500 m of a stop", ppl(s.population_within_500m)),
                   ("Share of Karachi Division", f"{s.share_within_500m_pct:.1f}%")]),
            figure("map_karachi.png", "Map of Karachi routes and stops over population density",
                   "Karachi routes and stops in the feed, by network, over estimated population."),
            observations(obs),
            figure("chart_karachi_hourly.png", "Line chart of weekday departures per hour on the Green Line and route 3-Exp",
                   "Weekday departures per hour from the first stop, in the busier direction, for the two Karachi routes with a timetable in the feed."),
            figure("chart_karachi_length.png", "Bar chart of route length for each Karachi route",
                   "Route length from the shapes in the feed (one route, R3, has no shape and uses straight lines between stops)."),
            "<section><h2>Routes</h2>",
            table(rt, ["route_short_name", "route_long_name", "network_name", "women", "unique_stops", "median_stop_spacing_m", "length_km", "weekday_departures"],
                  ["Route", "Name", "Network in feed", "Women only", "Stops", "Median stop gap (m)", "Length (km)", "Weekday departures"],
                  num={"unique_stops", "median_stop_spacing_m", "length_km", "weekday_departures"}),
            "</section>",
            sources_block(),
            f"""<section><h2>Limits</h2><ul>{COMMON_LIMITS}
<li>Only {int(s.routes_with_timetable)} Karachi routes have a timetable in the feed, so frequency cannot be compared across the network.</li>
<li>Route lengths describe the service pattern in the feed, which can extend beyond a dedicated busway.</li>
<li>The network names are the feed's own grouping. Other public transport in Karachi that is not in the feed is not covered.</li></ul></section>""",
            foot()]
    (DOCS / "karachi.html").write_text("\n".join(body), encoding="utf-8")


def page_islamabad():
    s = SUMMARY.loc["Islamabad"]
    r = pd.read_csv(OUT / "routes_islamabad.csv")
    c = pd.read_csv(OUT / "catchment_islamabad.csv").set_index("network")
    sy = pd.read_csv(OUT / "systems_islamabad.csv").set_index("network_name")
    metro = r[r.network_name == "Metro Bus"].set_index("route_long_name")
    feeder = r[(r.network_name == "Feeder bus") & r.median_headway_07_10_min.notna()]
    f10 = int((feeder.median_headway_07_10_min <= 12).sum())
    f30 = int((feeder.median_headway_07_10_min >= 30).sum())
    fare = FARES[FARES.city == "Islamabad"].fare_pkr.unique()
    ex = EXCLUDED[EXCLUDED.city == "Islamabad"]
    no_tt = r[r.weekday_departures.isna()].route_short_name.tolist()
    title = "Islamabad CDA Metro: open data analysis | Muhammad Owais, transportation data scientist"
    desc = (f"Open data look at the Islamabad CDA Metro network (Capital Development Authority Metro Bus and feeder routes): {int(s.routes)} routes, "
            f"{n(s.stop_locations)} stop locations, weekday frequencies and the population within 500 m of a stop.")
    gl, bl = metro.loc["Green Line"], metro.loc["Blue Line"]
    obs = [
        ("The feeder routes give most of the coverage",
         f"Stops on the {int(sy.loc['Feeder bus', 'routes'])} feeder routes are within 500 m of about {ppl(c.loc['Feeder bus', 'population_within_500m'])} people "
         f"({c.loc['Feeder bus', 'share_of_area_population_pct']:.1f}% of Islamabad Capital Territory). The two Metro Bus lines reach about "
         f"{ppl(c.loc['Metro Bus', 'population_within_500m'])} ({c.loc['Metro Bus', 'share_of_area_population_pct']:.1f}%). Together they reach {s.share_within_500m_pct:.1f}% of the estimated {ppl(s.area_population_kontur)} people.",
         "The feeder network is what puts public transport within walking distance for most people it serves, so its reliability matters as much as that of the Metro Bus lines."),
        ("The Metro Bus lines are the most frequent",
         f"In the feed's weekday timetable the Green Line has a median gap of {n(gl.median_headway_07_10_min)} minutes between 07:00 and 10:00 and the Blue Line "
         f"{n(bl.median_headway_07_10_min)} minutes, with {n(gl.weekday_departures)} and {n(bl.weekday_departures)} departures in the busier direction. "
         f"Their stops are about {n(gl.median_stop_spacing_m)} to {n(bl.median_stop_spacing_m)} m apart, compared with a median of {n(sy.loc['Feeder bus', 'median_stop_spacing_m'])} m on the feeder routes.",
         "The Metro Bus lines work as fast trunk lines and the feeders as local access, a common design for bus networks."),
        ("Feeder frequency varies widely",
         f"Of the {len(feeder)} feeder routes with a timetable, {f10} run every 12 minutes or better in the morning and {f30} run every 30 minutes or less often.",
         "On the less frequent routes, riders need to know departure times. Publishing them at stops and in apps would cut waiting time without adding buses."),
        ("Most stops serve a single route",
         f"Only {s.stop_locations_2plus_routes_pct:.1f}% of the {n(s.stop_locations)} stop locations are served by two or more routes, though the busiest is served by {int(s.max_routes_at_one_location)}.",
         "The network is mostly separate radial routes. The few shared stops are the places where transfer information will help most."),
        ("Fares are simple",
         f"The feed lists one single-journey fare of PKR {', '.join(fare)} for the routes in this analysis.",
         "A flat fare is easy to understand and makes transfers between feeder and Metro Bus routes simple to explain."),
    ]
    rt = r.copy()
    body = [head(title, desc, "islamabad.html", "img/map_islamabad.png"),
            "<h1>Islamabad CDA Metro: what open data shows about the bus network</h1>", AUTHOR_LINE,
            f"<p class=lede>This page looks at bus routes that an openly downloadable GTFS feed lists under the Capital Development Authority. "
            f"A route is included only if all of its stops lie inside Islamabad Capital Territory, allowing up to 250 m for stops on boundary roads. "
            f"{len(ex)} listed routes ({', '.join(ex.route_short_name)}) have stops further outside and are left out.</p>",
            tiles([("Routes analysed", int(s.routes)), ("Stop locations", n(s.stop_locations)),
                   ("Green Line median gap, 07:00 to 10:00", f"{n(gl.median_headway_07_10_min)} min"),
                   ("Median gap between stops", f"{n(s.median_stop_spacing_m)} m"),
                   ("People within 500 m of a stop", ppl(s.population_within_500m)),
                   ("Share of ICT population", f"{s.share_within_500m_pct:.1f}%")]),
            figure("map_islamabad.png", "Map of Islamabad routes and stops over population density",
                   "Routes listed under the Capital Development Authority in the feed, inside Islamabad Capital Territory (dashed line), over estimated population. Areas outside the territory are left blank."),
            observations(obs),
            figure("chart_islamabad_headway.png", "Bar chart of median morning minutes between departures for each Islamabad route",
                   "Median gap between weekday departures from the first stop, 07:00 to 10:00, busier direction, from the feed timetable."),
            "<section><h2>Routes</h2>",
            table(rt, ["route_short_name", "route_long_name", "network_name", "unique_stops", "median_stop_spacing_m", "length_km", "weekday_departures", "median_headway_07_10_min"],
                  ["Route", "Name", "Network in feed", "Stops", "Median stop gap (m)", "Length (km)*", "Weekday departures", "Gap 07:00 to 10:00 (min)"],
                  num={"unique_stops", "median_stop_spacing_m", "length_km", "weekday_departures", "median_headway_07_10_min"}),
            f"<p class=note>* From the feed's route shape where there is one; {int(s.routes_with_straight_line_length)} routes have no shape and use straight lines between stops, which understates road distance.</p></section>",
            sources_block(),
            f"""<section><h2>Limits</h2><ul>{COMMON_LIMITS}
<li>Route ownership comes from the agency named in the feed, which is unofficial. Routes that the feed does not list under the Capital Development Authority are not covered, and the feed does not show whether a route uses electric buses.</li>
<li>{len(no_tt)} routes ({', '.join(no_tt)}) have stops but no timetable in the feed.</li>
<li>{int(s.stop_records_outside_area)} stop records lie just outside the territory boundary on boundary roads. They are shown on the map but not counted in the catchment.</li></ul></section>""",
            foot()]
    (DOCS / "islamabad.html").write_text("\n".join(body), encoding="utf-8")


def page_index():
    s = SUMMARY
    title = "Public transport in Peshawar, Karachi and Islamabad: open data analysis | Muhammad Owais, transportation data scientist"
    desc = ("What open data shows about public transport in Peshawar, Karachi and Islamabad: routes, stops, "
            "frequencies and how many people live within 500 m of a stop.")
    cards = []
    for key, cfg in CITIES.items():
        r = s.loc[cfg["title"]]
        cards.append(f"""<a class="card" href="{key}.html"><img src="img/map_{key}.png" alt="Map of {cfg['title']} routes" loading="lazy">
<h3>{cfg['title']}</h3><p>{int(r.routes)} routes &middot; {n(r.stop_locations)} stop locations &middot; {r.share_within_500m_pct:.1f}% of {cfg['area_name']} within 500 m of a stop</p></a>""")
    comp = s.reset_index()
    comp["area_population_kontur"] = comp.area_population_kontur.map(n)
    comp["population_within_500m"] = comp.population_within_500m.map(n)
    body = [head(title, desc, "", "img/map_karachi.png"),
            "<h1>Public transport in Peshawar, Karachi and Islamabad: what open data shows</h1>", AUTHOR_LINE,
            "<p class=lede>Pakistan's newer public transport systems are visible in open data mainly through one unofficial GTFS feed. "
            "This project uses that feed, open population estimates and OpenStreetMap boundaries to describe the bus rapid transit and bus networks "
            "in three cities: how many routes and stops there are, how often buses are stated to run, and how many people live within 500 m of a stop. "
            "Each city page ends with its sources and limits.</p>",
            f'<section class="cards">{"".join(cards)}</section>',
            "<section><h2>Three cities side by side</h2>",
            table(comp, ["city", "study_area", "routes", "stop_locations", "route_km_distinct_alignments", "median_stop_spacing_m",
                         "area_population_kontur", "population_within_500m", "share_within_500m_pct", "routes_with_timetable"],
                  ["City", "Study area", "Routes", "Stop locations", "Km of distinct alignments", "Median stop gap (m)",
                   "Population (Kontur)", "Within 500 m of a stop", "Share (%)", "Routes with timetable"],
                  num={"routes", "stop_locations", "route_km_distinct_alignments", "median_stop_spacing_m", "area_population_kontur",
                       "population_within_500m", "share_within_500m_pct", "routes_with_timetable"}),
            "<p class=note>Study areas are administrative areas of very different size and character, so the shares are not a ranking. Each one describes reach within its own area.</p></section>",
            """<section><h2>Scope</h2><ul>
<li><strong>Peshawar:</strong> Peshawar BRT routes listed under TransPeshawar.</li>
<li><strong>Karachi:</strong> routes listed under the Sindh Mass Transit Authority agency entry for Karachi: the People's Bus Service and the services the feed groups as Karachi Breeze (Green Line, Orange Line and two related routes).</li>
<li><strong>Islamabad:</strong> routes listed under the Capital Development Authority whose stops lie inside Islamabad Capital Territory.</li>
</ul></section>""",
            f"""<section><h2>Method in brief</h2><ol>
<li>Searched the Mobility Database catalogue and the Humanitarian Data Exchange for GTFS feeds, and searched the web for feeds published by the operators. The only downloadable feed found for these cities is the PakBus feed, which is unofficial and available for non-commercial use. No official operator feed with an open licence was found.</li>
<li>Kept only the agencies and cities in scope, then measured routes, stops, stop spacing and route length. Where the feed has a timetable, counted weekday departures and the median gap between buses from 07:00 to 10:00; for Peshawar, read the stated frequency from each route description.</li>
<li>Estimated walking catchment as the Kontur population within 500 m (straight line) of any stop inside the study area.</li>
<li>All numbers on these pages are read from the CSV files in <a href="{REPO_URL}/tree/main/output">output/</a>, produced by the Python code in <a href="{REPO_URL}/tree/main/src">src/</a>.</li>
</ol></section>""",
            """<section><h2>The main gap: official open timetables</h2>
<p>The feed gives a usable picture of where routes and stops are. What it cannot give, for most routes, is when buses run. An official GTFS feed published by each operator, with timetables or frequencies and an open licence, would make it possible to measure waiting times, access to jobs and services, and change over time, and would let journey-planning apps show every route in these networks.</p></section>""",
            sources_block(),
            foot()]
    (DOCS / "index.html").write_text("\n".join(body), encoding="utf-8")


CSS = """:root{--text:#191919;--muted:#666;--line:#e5e5e5;--accent:#257de0;--bg:#fff;--soft:#f6f7f9}
*{box-sizing:border-box}body{margin:0;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--text);background:var(--bg)}
.top{border-bottom:1px solid var(--line);background:var(--soft)}.top nav{max-width:1000px;margin:0 auto;padding:.7rem 1.2rem;display:flex;gap:1.2rem;flex-wrap:wrap}
.top a{color:var(--text);text-decoration:none;font-weight:600}.top a:hover{color:var(--accent)}
main{max-width:1000px;margin:0 auto;padding:1.5rem 1.2rem 3rem}h1{font-size:1.9rem;line-height:1.25;margin:.5rem 0}
h2{font-size:1.35rem;margin-top:2.4rem;border-top:1px solid var(--line);padding-top:1.2rem}h3{font-size:1.05rem;margin:.2rem 0}
a{color:var(--accent)}.byline{color:var(--muted);font-size:.95rem}.lede{font-size:1.08rem}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.8rem;margin:1.5rem 0}
.tile{background:var(--soft);border:1px solid var(--line);border-radius:6px;padding:.8rem}.tile .v{font-size:1.5rem;font-weight:700}.tile .k{color:var(--muted);font-size:.85rem}
figure{margin:1.8rem 0}figure img{width:100%;height:auto;border:1px solid var(--line);border-radius:4px}figcaption{color:var(--muted);font-size:.9rem;margin-top:.4rem}
.obs{padding-left:1.2rem}.obs li{margin-bottom:1.2rem}.means{background:var(--soft);border-left:3px solid var(--accent);padding:.5rem .8rem}
.tablewrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.88rem}th,td{border-bottom:1px solid var(--line);padding:.4rem .5rem;text-align:left;vertical-align:top}
th{background:var(--soft)}td.num,th.num{text-align:right}.note{color:var(--muted);font-size:.88rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:1rem;margin:1.5rem 0}
.card{display:block;border:1px solid var(--line);border-radius:6px;padding:.8rem;text-decoration:none;color:var(--text)}.card:hover{border-color:var(--accent)}
.card img{width:100%;height:170px;object-fit:cover;border-radius:4px}.card p{color:var(--muted);font-size:.9rem;margin:.3rem 0 0}
.sources li{margin-bottom:.5rem}footer{border-top:1px solid var(--line);background:var(--soft);color:var(--muted);font-size:.85rem}
footer p{max-width:1000px;margin:.6rem auto;padding:0 1.2rem}
"""


def main():
    DOCS.mkdir(exist_ok=True)
    (DOCS / "style.css").write_text(CSS, encoding="utf-8")
    page_index()
    page_peshawar()
    page_karachi()
    page_islamabad()
    urls = [""] + [f"{k}.html" for k in CITIES]
    sm = "".join(f"<url><loc>{SITE_URL}{u}</loc><lastmod>{TODAY}</lastmod></url>" for u in urls)
    (DOCS / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n',
        encoding="utf-8")
    (DOCS / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")


if __name__ == "__main__":
    main()
