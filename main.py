#!/usr/bin/env python3
import argparse
from dotenv import load_dotenv

load_dotenv()

from orchestrator import Orchestrator
from state import StateManager


def main():
    parser = argparse.ArgumentParser(description="B2B Babycam Lead Crawler")
    parser.add_argument("--region", "-r", default="DACH", choices=["DACH", "EU", "NA", "ASIA"],
                        help="Zielregion (default: DACH)")
    parser.add_argument("--marketplace", "-m", action="store_true",
                        help="Marketplace-Modus: Durchsucht B2B-Marktplätze wie Alibaba, WLW etc.")
    parser.add_argument("--status", action="store_true", help="Zeige aktuellen Status")
    parser.add_argument("--reset", action="store_true", help="Lösche alle Daten und starte neu")
    args = parser.parse_args()

    if args.status:
        mgr = StateManager()
        print(mgr.state.get_summary(args.region, args.marketplace))
        print(f"\n--- Dateien ---")
        print(f"Hersteller: {len(mgr.state.manufacturers)}")
        print(f"Relevante Retailer: {len(mgr.state.retailers)}")
        print(f"Konkurrenten: {len(mgr.state.competitors)}")
        print(f"Marketplace-Leads: {len(mgr.state.marketplace_leads)}")
        return

    if args.reset:
        import shutil
        from pathlib import Path
        path = Path("crawler_state")
        if path.exists():
            shutil.rmtree(path)
            print("State gelöscht.")
        return

    orch = Orchestrator(region=args.region, marketplace_mode=args.marketplace)
    orch.run()


if __name__ == "__main__":
    main()