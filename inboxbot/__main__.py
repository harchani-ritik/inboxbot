"""Command line entry point.

    python3 -m inboxbot          triage the inbox and write output/
    python3 -m inboxbot serve    triage, then open the web UI
"""

from __future__ import annotations

import argparse

from .config import load_settings
from .pipeline import run
from .storage import REPORT_FILE, RESULTS_FILE, save_results

_ACTIONS = {"draft_reply": "DRAFT", "route": "ROUTE", "ignore": "IGNORE"}


def main() -> None:
    parser = argparse.ArgumentParser(prog="inboxbot", description="Triage a support inbox and draft safe replies.")
    parser.add_argument("command", nargs="?", choices=("run", "serve"), default="run")
    args = parser.parse_args()

    settings = load_settings()
    if args.command == "serve":
        from .server import serve

        serve(settings)
        return

    results = run(settings)
    save_results(results, settings.output_dir)
    print_summary(results, settings)


def print_summary(results: dict, settings) -> None:
    engine = results["engine"]
    if engine["model"] and engine["model_error"]:
        print(f"Engine: Gemini failed ({engine['model_error']}); the rest of the run used rules and templates")
    elif engine["model"]:
        print(f"Engine: Gemini ({engine['model']})")
    elif settings.use_model:
        print("Engine: rules and templates (use_model is on, but GEMINI_API_KEY is not set)")
    else:
        print("Engine: rules and templates (use_model is off)")
    print()
    for email in results["emails"]:
        target = email["team"] or ""
        print(f"  {email['id']}  {_ACTIONS[email['action']]:<6} {target:<17} {email['reason']}")
    summary = results["summary"]
    print()
    print(
        f"{summary['total']} emails: {summary['drafted']} drafts, "
        f"{summary['routed']} routed, {summary['ignored']} ignored."
    )
    print(f"Wrote {settings.output_dir / RESULTS_FILE} and {settings.output_dir / REPORT_FILE}")


if __name__ == "__main__":
    main()
