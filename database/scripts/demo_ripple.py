"""Demo: news text -> entity extraction -> Neo4j risk update -> ripple effect.

Usage (from the database folder):
    py scripts\\demo_ripple.py --reset
    py scripts\\demo_ripple.py --text "Dockworkers strike at the Port of Rotterdam"
    py scripts\\demo_ripple.py --events data\\sample_events.json
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from risk_engine import (apply_disruption, classify, extract_entities, get_driver,
                         load_entities, reset_risk, top_risks)

DEFAULT_TEXT = ("Dockworkers announce a major strike at the Port of Rotterdam, "
                "halting container operations across Europe.")


def show(rows):
    if not rows:
        print("   (no downstream nodes affected)")
    for r in rows:
        print(f"   hop {r['hops']}: {r['name']} ({r['type']}) -> risk {r['risk']}")


def run_event(session, entity_id, entity_name, dtype, severity, description):
    print(f"\n[Disruption] {dtype} at {entity_name} (severity {severity})")
    show(apply_disruption(session, entity_id, dtype, severity, description))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", help="news text to analyse")
    ap.add_argument("--events", help="JSON file of pre-extracted events")
    ap.add_argument("--reset", action="store_true", help="clear all risk scores and disruptions")
    args = ap.parse_args()

    with get_driver() as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            if args.reset:
                reset_risk(session)
                print("Risk scores reset to 0 and Disruption nodes removed.")
                return

            entities = load_entities(session)
            names = {e["id"]: e["name"] for e in entities}

            if args.events:
                events = json.loads(Path(args.events).read_text(encoding="utf-8"))
                for ev in events:
                    run_event(session, ev["entity_id"], names.get(ev["entity_id"], ev["entity_id"]),
                              ev["type"], ev["severity"], ev.get("description", ""))
            else:
                text = args.text or DEFAULT_TEXT
                print(f"News: {text}")
                found = extract_entities(text, entities)
                dtype, severity = classify(text)
                print(f"Entities found: {[e['name'] for e in found] or 'none'}")
                print(f"Disruption type: {dtype}, severity: {severity}")
                for e in found:
                    run_event(session, e["id"], e["name"], dtype, severity, text)

            print("\nHighest-risk nodes now:")
            for r in top_risks(session):
                print(f"   {r['risk']:.2f}  {r['name']} ({r['type']})")


if __name__ == "__main__":
    main()
