"""
Apollo Lead Generation Agent — Lead Scoring Engine
====================================================
Implements the lead scoring algorithm:

  +2  Hiring security roles
  +2  Multiple branch locations
  +2  Cloud migration signals
  +1  Regulated industry
  +2  Firewall / SIEM signals
  +1  Expansion news

Score Interpretation:
  0–3  = Low
  4–6  = Medium
  7+   = High

Provides:
  • Python scoring function
  • Pseudocode reference
  • CRM (Google Sheets) formula
"""

import logging
from typing import Any, Dict, List, Optional

from config import (
    SCORING_WEIGHTS,
    SCORE_THRESHOLDS,
    REGULATED_INDUSTRIES,
    HIRING_KEYWORDS,
    TECH_STACK_SIGNALS,
)

logger = logging.getLogger("apollo_agent.scoring")


# ---------------------------------------------------------------------------
# Core Scoring Function
# ---------------------------------------------------------------------------

def score_lead(lead: Dict[str, Any], signals: Optional[Dict[str, bool]] = None) -> int:
    """
    Calculate lead score based on available signals.

    Parameters
    ----------
    lead : dict
        Canonical lead record (from apollo_client.extract_lead).
    signals : dict, optional
        Override auto-detected signals. Keys:
            hiring_security_roles, multiple_branch_locations,
            cloud_migration_signals, regulated_industry,
            firewall_siem_signals, expansion_news

    Returns
    -------
    int
        Composite lead score (0–10+).
    """
    score = 0

    if signals is None:
        signals = detect_signals(lead)

    for signal_name, is_present in signals.items():
        if is_present and signal_name in SCORING_WEIGHTS:
            score += SCORING_WEIGHTS[signal_name]

    return score


def detect_signals(lead: Dict[str, Any]) -> Dict[str, bool]:
    """
    Auto-detect scoring signals from a lead record.

    Uses heuristics on the structured lead fields.
    """
    industry = (lead.get("industry") or "").strip()
    employee_size = lead.get("employee_size", 0) or 0

    return {
        "hiring_security_roles": lead.get("cybersecurity_signal", False),
        "multiple_branch_locations": employee_size >= 200,
        "cloud_migration_signals": lead.get("ai_signal", False),
        "regulated_industry": industry in REGULATED_INDUSTRIES,
        "firewall_siem_signals": lead.get("cybersecurity_signal", False),
        "expansion_news": lead.get("connectivity_signal", False),
    }


def score_category(score: int) -> str:
    """Return human-readable score category."""
    for category, (lo, hi) in SCORE_THRESHOLDS.items():
        if lo <= score <= hi:
            return category
    return "low"


def score_leads(leads: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Score a batch of leads in-place and return them sorted by score descending.
    """
    for lead in leads:
        signals = detect_signals(lead)
        lead["lead_score"] = score_lead(lead, signals)
        lead["score_category"] = score_category(lead["lead_score"])

        # Derive urgency score (0-10 scale mapped from lead score)
        lead["urgency_score"] = min(10, lead["lead_score"])

        # Derive opportunity type
        opp_parts = []
        if lead.get("cybersecurity_signal"):
            opp_parts.append("Cybersecurity")
        if lead.get("connectivity_signal"):
            opp_parts.append("Connectivity")
        if lead.get("ai_signal"):
            opp_parts.append("AI/Automation")
        lead["opportunity_type"] = " + ".join(opp_parts) if opp_parts else "General IT"

    leads.sort(key=lambda x: x.get("lead_score", 0), reverse=True)
    logger.info(
        "Scored %d leads — High: %d, Medium: %d, Low: %d",
        len(leads),
        sum(1 for l in leads if l.get("score_category") == "high"),
        sum(1 for l in leads if l.get("score_category") == "medium"),
        sum(1 for l in leads if l.get("score_category") == "low"),
    )
    return leads


# ---------------------------------------------------------------------------
# Pseudocode Reference
# ---------------------------------------------------------------------------

PSEUDOCODE = """
FUNCTION score_lead(lead):
    score = 0

    IF lead.hiring_security_roles THEN score += 2
    IF lead.multiple_branch_locations THEN score += 2
    IF lead.cloud_migration_signals THEN score += 2
    IF lead.regulated_industry THEN score += 1
    IF lead.firewall_siem_signals THEN score += 2
    IF lead.expansion_news THEN score += 1

    IF score >= 7 THEN category = "High"
    ELSE IF score >= 4 THEN category = "Medium"
    ELSE category = "Low"

    RETURN score, category
END FUNCTION
"""

# ---------------------------------------------------------------------------
# CRM Formula (Google Sheets)
# ---------------------------------------------------------------------------

CRM_FORMULA = """
=LET(
  hiring, IF(K2=TRUE, 2, 0),
  branches, IF(D2>=200, 2, 0),
  cloud, IF(M2=TRUE, 2, 0),
  regulated, IF(OR(C2="Financial Services", C2="Insurance", C2="Healthcare", C2="Telecommunications"), 1, 0),
  firewall, IF(L2=TRUE, 2, 0),
  expansion, IF(K2=TRUE, 1, 0),
  score, hiring + branches + cloud + regulated + firewall + expansion,
  score
)

Category formula (adjacent cell):
=IF(O2>=7, "High", IF(O2>=4, "Medium", "Low"))

Where columns:
  C = Industry
  D = Employee Size
  K = Connectivity Signal
  L = Cybersecurity Signal
  M = AI Signal
  O = Lead Score
"""
