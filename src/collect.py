"""Runs the collectors: `python -m src.collect [--only NAME[,NAME...]]`."""
import argparse
import json
import sys
import time

from src import (collect_moves, collect_pageviews, collect_post45, collect_seattle, collect_wikidata,
                 collect_wikipedia, fetch, settings)

MODULES = {"post45": collect_post45, "wikidata": collect_wikidata, "wikipedia": collect_wikipedia,
           "pageviews": collect_pageviews, "moves": collect_moves, "seattle": collect_seattle}
DEFAULT = [name for name in MODULES if name != "moves"]    # moves only when named in --only


def run_all(names, cfg, today=None, sleep=time.sleep, report=None):
    """Run the named collectors in the fixed order; the first FetchError stops the rest.

    `report(name, summary)` is called after each collector, so a later failure does not hide earlier lines."""
    results = []
    for name in MODULES:
        if name in names:
            summary = MODULES[name].run(cfg, today=today, sleep=sleep)
            results.append((name, summary))
            if report:
                report(name, summary)
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.collect")
    parser.add_argument("--only", help="comma-separated names from: " + ", ".join(MODULES))
    args = parser.parse_args(argv)
    names = DEFAULT if args.only is None else [n.strip() for n in args.only.split(",") if n.strip()]
    unknown = [n for n in names if n not in MODULES]
    if unknown:
        parser.error(f"unknown collector: {', '.join(unknown)}")
    cfg = settings.load()
    try:
        run_all(names, cfg, report=lambda name, summary: print(
            f"{name}: {json.dumps(summary, ensure_ascii=False)}", flush=True))
    except fetch.FetchError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
