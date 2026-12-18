"""Run the whole pipeline: download, analyse, draw, build the site."""
import analysis
import build_site
import download
import maps

if __name__ == "__main__":
    download.fetch_all()
    analysis.main()
    maps.main()
    build_site.main()
    print("done: see output/ and docs/")
