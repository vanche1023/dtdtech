"""
Apollo Lead Generation Agent — Main Orchestrator
==================================================
Implements the full 7-step automation architecture:

  Step 1: Pull filtered leads from Apollo API
  Step 2: Clean + deduplicate data
  Step 3: Apply lead scoring algorithm
  Step 4: Call OpenAI API to generate personalization
  Step 5: Push results to Google Sheets CRM
  Step 6: Track outreach stage
  Step 7: Update status automatically

Also implements the 15-8-1 weekly execution model.

Usage:
    python main.py                  # Full daily pipeline
    python main.py --score-only     # Score existing leads (no API calls)
    python main.py --personalize    # Personalize top leads only
    python main.py --status         # Print pipeline KPI summary
"""

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List

from config import (
    ENV,
    DAILY_TARGETS,
    WEEKLY_TARGETS,
    EXAMPLE_LEAD,
    LEAD_SCHEMA,
    logger as root_logger,
)
from apollo_client import ApolloClient
from scoring_engine import score_leads, score_category
from personalization_engine import personalize_leads
from crm_sync import CRMSync

logger = logging.getLogger("apollo_agent.main")


# ---------------------------------------------------------------------------
# Step 2: Clean + Deduplicate
# ---------------------------------------------------------------------------

def clean_and_deduplicate(
    leads: List[Dict[str, Any]],
    existing_companies: List[str],
) -> List[Dict[str, Any]]:
    """
    Remove duplicates against existing CRM data and clean fields.
    """
    cleaned: List[Dict[str, Any]] = []
    seen_names = set(existing_companies)

    for lead in leads:
        company = (lead.get("company_name") or "").strip().lower()
        if not company:
            logger.debug("Skipping lead with empty company name.")
            continue
        if company in seen_names:
            logger.debug("Skipping duplicate: %s", company)
            continue
        seen_names.add(company)

        # Clean whitespace
        for key in ["decision_maker_name", "decision_maker_title", "country", "industry"]:
            if lead.get(key):
                lead[key] = lead[key].strip()

        cleaned.append(lead)

    logger.info(
        "Cleaned %d leads → %d after dedup (removed %d).",
        len(leads), len(cleaned), len(leads) - len(cleaned),
    )
    return cleaned


# ---------------------------------------------------------------------------
# Full Daily Pipeline
# ---------------------------------------------------------------------------

def run_daily_pipeline(
    max_leads: int = 20,
    personalize_top_n: int = 10,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Execute the full 7-step daily pipeline.

    Parameters
    ----------
    max_leads : int
        Number of new leads to pull from Apollo.
    personalize_top_n : int
        Number of top-scored leads to personalize with AI.
    dry_run : bool
        If True, skip CRM push and print results to stdout.

    Returns
    -------
    dict
        Summary of the pipeline run.
    """
    summary: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "leads_fetched": 0,
        "leads_after_dedup": 0,
        "leads_scored": 0,
        "leads_personalized": 0,
        "leads_pushed_to_crm": 0,
        "errors": [],
    }

    # -- Validate environment --
    missing = ENV.validate()
    if missing and not dry_run:
        msg = f"Missing required environment variables: {', '.join(missing)}"
        logger.error(msg)
        summary["errors"].append(msg)
        return summary

    # -- Step 1: Pull filtered leads from Apollo API --
    logger.info("=" * 60)
    logger.info("STEP 1: Pulling leads from Apollo API")
    logger.info("=" * 60)

    try:
        apollo = ApolloClient()
        pages_needed = max(1, max_leads // 25 + 1)
        raw_leads = apollo.fetch_and_extract(max_pages=pages_needed, per_page=25)
        summary["leads_fetched"] = len(raw_leads)
    except Exception as exc:
        logger.error("Failed to fetch leads from Apollo: %s", exc)
        summary["errors"].append(str(exc))
        return summary

    # -- Step 2: Clean + deduplicate --
    logger.info("=" * 60)
    logger.info("STEP 2: Cleaning and deduplicating")
    logger.info("=" * 60)

    existing_companies: List[str] = []
    if not dry_run:
        try:
            crm = CRMSync()
            crm.connect()
            crm.initialize_sheet()
            existing_companies = crm.get_existing_companies()
        except Exception as exc:
            logger.warning("Could not read existing CRM data: %s", exc)

    leads = clean_and_deduplicate(raw_leads, existing_companies)
    leads = leads[:max_leads]  # cap to daily target
    summary["leads_after_dedup"] = len(leads)

    # -- Step 3: Apply lead scoring --
    logger.info("=" * 60)
    logger.info("STEP 3: Scoring leads")
    logger.info("=" * 60)

    leads = score_leads(leads)
    summary["leads_scored"] = len(leads)

    # -- Step 4: Personalize top leads with OpenAI --
    logger.info("=" * 60)
    logger.info("STEP 4: Personalizing top %d leads", personalize_top_n)
    logger.info("=" * 60)

    try:
        leads = personalize_leads(leads, top_n=personalize_top_n)
        summary["leads_personalized"] = min(personalize_top_n, len(leads))
    except Exception as exc:
        logger.error("Personalization failed: %s", exc)
        summary["errors"].append(f"Personalization: {exc}")

    # -- Step 5: Push to CRM --
    logger.info("=" * 60)
    logger.info("STEP 5: Pushing to CRM")
    logger.info("=" * 60)

    if dry_run:
        logger.info("DRY RUN — printing leads to stdout instead of CRM.")
        print(json.dumps(leads[:3], indent=2, default=str))
    else:
        try:
            pushed = crm.push_leads(leads)
            summary["leads_pushed_to_crm"] = pushed
        except Exception as exc:
            logger.error("CRM push failed: %s", exc)
            summary["errors"].append(f"CRM push: {exc}")

    # -- Step 6 & 7: Track outreach stage (initial) --
    logger.info("=" * 60)
    logger.info("STEP 6-7: Pipeline stage set to 'new_lead' for all new entries")
    logger.info("=" * 60)

    # Print summary
    logger.info("=" * 60)
    logger.info("PIPELINE SUMMARY")
    logger.info("=" * 60)
    for k, v in summary.items():
        logger.info("  %s: %s", k, v)

    return summary


# ---------------------------------------------------------------------------
# KPI Dashboard
# ---------------------------------------------------------------------------

def print_kpi_dashboard() -> None:
    """Print weekly KPI dashboard from CRM data."""
    try:
        crm = CRMSync()
        crm.connect()
        pipeline = crm.get_pipeline_summary()
        scores = crm.get_score_distribution()
    except Exception as exc:
        logger.error("Cannot generate KPI dashboard: %s", exc)
        return

    total = sum(pipeline.values())
    conversations = pipeline.get("replied", 0) + pipeline.get("discovery_scheduled", 0)
    discovery_calls = pipeline.get("discovery_completed", 0)
    closed = pipeline.get("closed_won", 0)

    print("\n" + "=" * 60)
    print("  WEEKLY KPI DASHBOARD — 15-8-1 SYSTEM")
    print("=" * 60)
    print(f"\n  Total leads in CRM:        {total}")
    print(f"\n  --- Pipeline Stages ---")
    for stage, count in sorted(pipeline.items()):
        print(f"    {stage:<25} {count}")
    print(f"\n  --- Score Distribution ---")
    for cat, count in sorted(scores.items()):
        print(f"    {cat:<25} {count}")
    print(f"\n  --- Weekly Targets ---")
    print(f"    Conversations (target {WEEKLY_TARGETS['conversations']}):   {conversations}")
    print(f"    Discovery calls (target {WEEKLY_TARGETS['discovery_calls']}):  {discovery_calls}")
    print(f"    Closed deals (target {WEEKLY_TARGETS['closed_deals']}):    {closed}")
    print(f"\n  --- Daily Targets ---")
    for metric, target in DAILY_TARGETS.items():
        print(f"    {metric:<30} target: {target}")
    print("=" * 60 + "\n")


# ---------------------------------------------------------------------------
# KPI Dashboard Schema (JSON)
# ---------------------------------------------------------------------------

KPI_DASHBOARD_SCHEMA = {
    "dashboard_name": "Apollo Lead Gen — 15-8-1 Weekly KPI",
    "refresh_frequency": "daily",
    "metrics": {
        "total_leads": {"source": "CRM row count", "type": "integer"},
        "leads_by_stage": {
            "source": "Pipeline Stage column",
            "type": "dict[stage -> count]",
        },
        "leads_by_score": {
            "source": "Score Category column",
            "type": "dict[category -> count]",
        },
        "daily_new_leads": {"target": 20, "type": "integer"},
        "daily_personalized": {"target": 10, "type": "integer"},
        "daily_connections_sent": {"target": 10, "type": "integer"},
        "daily_emails_sent": {"target": 10, "type": "integer"},
        "weekly_conversations": {"target": 15, "type": "integer"},
        "weekly_discovery_calls": {"target": 8, "type": "integer"},
        "weekly_closed_deals": {"target": 1, "type": "integer"},
        "conversion_rate_lead_to_conversation": {"formula": "conversations / total_leads", "type": "percentage"},
        "conversion_rate_conversation_to_discovery": {"formula": "discovery_calls / conversations", "type": "percentage"},
        "conversion_rate_discovery_to_close": {"formula": "closed_deals / discovery_calls", "type": "percentage"},
    },
}


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Apollo Lead Generation Agent — Daily Pipeline"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run pipeline without pushing to CRM (prints sample output).",
    )
    parser.add_argument(
        "--max-leads",
        type=int,
        default=DAILY_TARGETS["new_leads_added"],
        help=f"Max leads to fetch (default: {DAILY_TARGETS['new_leads_added']}).",
    )
    parser.add_argument(
        "--personalize-top",
        type=int,
        default=DAILY_TARGETS["high_score_personalized"],
        help=f"Number of top leads to personalize (default: {DAILY_TARGETS['high_score_personalized']}).",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Print KPI dashboard from CRM data.",
    )
    parser.add_argument(
        "--example",
        action="store_true",
        help="Print example lead record and schema.",
    )

    args = parser.parse_args()

    if args.example:
        print("\n--- LEAD SCHEMA ---")
        print(json.dumps(LEAD_SCHEMA, indent=2))
        print("\n--- EXAMPLE LEAD ---")
        print(json.dumps(EXAMPLE_LEAD, indent=2, default=str))
        print("\n--- KPI DASHBOARD SCHEMA ---")
        print(json.dumps(KPI_DASHBOARD_SCHEMA, indent=2))
        return

    if args.status:
        print_kpi_dashboard()
        return

    summary = run_daily_pipeline(
        max_leads=args.max_leads,
        personalize_top_n=args.personalize_top,
        dry_run=args.dry_run,
    )

    if summary.get("errors"):
        logger.warning("Pipeline completed with %d error(s).", len(summary["errors"]))
        sys.exit(1)
    else:
        logger.info("Pipeline completed successfully.")


if __name__ == "__main__":
    main()
