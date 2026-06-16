"""
Entry point for the Amar Passport multi-agent system.

Usage:
    python main.py            # runs all built-in demo scenarios
    python main.py --quick    # only runs the first (assignment-spec) scenario

Each run kicks off a fresh Crew with verbose=True so the terminal shows the
four agents reasoning, calling tools, and producing the final bilingual report.
"""

from __future__ import annotations

import argparse
import sys

from agents import build_agents
from tasks import build_crew


DEMO_PROFILES = [
    {
        "label": "Assignment example - 24yo private sector, urgent Dhaka",
        "profile": {
            "age": 24,
            "profession": "private sector employee",
            "page_count": 64,
            "validity_years": 10,
            "delivery_speed": "express",
            "id_document": "NID",
            "name_change": False,
            "city": "Dhaka",
            "notes": "Business trip in two weeks - needs the passport urgently.",
        },
    },
    {
        "label": "Inconsistency case - 15yo asking for a 10-year passport",
        "profile": {
            "age": 15,
            "profession": "student",
            "page_count": 48,
            "validity_years": 10,
            "delivery_speed": "regular",
            "id_document": "Birth Registration",
            "name_change": False,
            "city": "Chattogram",
            "notes": (
                "Applicant insists on a 10-year passport even though they are a minor. "
                "Policy Guardian must flag and override to 5-year."
            ),
        },
    },
    {
        "label": "Government employee - 38yo, regular delivery, 48 pages, 10 years",
        "profile": {
            "age": 38,
            "profession": "government",
            "page_count": 48,
            "validity_years": 10,
            "delivery_speed": "regular",
            "id_document": "NID",
            "name_change": False,
            "city": "Rajshahi",
            "notes": "Posted at upazila office, needs NOC.",
        },
    },
    {
        "label": "Senior citizen - 70yo, super express, name change after remarriage",
        "profile": {
            "age": 70,
            "profession": "retired",
            "page_count": 48,
            "validity_years": 5,
            "delivery_speed": "super_express",
            "id_document": "NID",
            "name_change": True,
            "city": "Sylhet",
            "notes": "Recently remarried, name on the new passport will differ from the previous one.",
        },
    },
]


def _print_separator(title: str) -> None:
    bar = "=" * 78
    print(f"\n{bar}\n  {title}\n{bar}\n", flush=True)


def run_scenario(label: str, profile: dict, verbose: bool = True) -> str:
    _print_separator(label)
    print("Applicant profile:")
    for k, v in profile.items():
        print(f"  {k}: {v}")
    print(flush=True)

    agents = build_agents(verbose=verbose)
    crew = build_crew(agents, profile, verbose=verbose)
    result = crew.kickoff()

    print("\n--- FINAL PASSPORT READINESS REPORT ---\n", flush=True)
    print(str(result), flush=True)
    return str(result)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Amar Passport CrewAI demo.")
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Run only the first (assignment-spec) scenario.",
    )
    parser.add_argument(
        "--scenario",
        type=int,
        default=None,
        help="Run only scenario N (1-indexed). E.g. --scenario 2 runs the 15yo case.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Disable verbose agent reasoning (still prints the final report).",
    )
    args = parser.parse_args()

    if args.scenario is not None:
        scenarios = [DEMO_PROFILES[args.scenario - 1]]
    elif args.quick:
        scenarios = DEMO_PROFILES[:1]
    else:
        scenarios = DEMO_PROFILES
    verbose = not args.quiet

    for s in scenarios:
        try:
            run_scenario(s["label"], s["profile"], verbose=verbose)
        except Exception as exc:
            print(f"\n[ERROR in scenario '{s['label']}']: {exc}\n", flush=True)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
