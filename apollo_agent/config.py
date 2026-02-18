"""
Apollo Lead Generation Agent — Configuration Module
=====================================================
Centralizes ICP definitions, Apollo filter strategy, environment variables,
target geography, industries, titles, and security configuration.

LATAM Technology Consulting Company — B2B Lead Generation
"""

import os
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Optional

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(format=LOG_FORMAT, level=getattr(logging, LOG_LEVEL, logging.INFO))
logger = logging.getLogger("apollo_agent")

# ---------------------------------------------------------------------------
# Environment Variables (NEVER hardcode secrets)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class EnvConfig:
    """All external credentials loaded from environment variables."""

    apollo_api_key: str = field(default_factory=lambda: os.environ.get("APOLLO_API_KEY", ""))
    openai_api_key: str = field(default_factory=lambda: os.environ.get("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.environ.get("OPENAI_MODEL", "gpt-4o"))
    google_sheets_credentials_path: str = field(
        default_factory=lambda: os.environ.get("GOOGLE_SHEETS_CREDENTIALS", "credentials.json")
    )
    google_sheet_id: str = field(default_factory=lambda: os.environ.get("GOOGLE_SHEET_ID", ""))
    apollo_base_url: str = "https://api.apollo.io/v1"
    max_retries: int = 3
    retry_backoff: float = 2.0
    request_timeout: int = 30

    def validate(self) -> List[str]:
        """Return list of missing required env vars."""
        missing: List[str] = []
        if not self.apollo_api_key:
            missing.append("APOLLO_API_KEY")
        if not self.openai_api_key:
            missing.append("OPENAI_API_KEY")
        if not self.google_sheet_id:
            missing.append("GOOGLE_SHEET_ID")
        # Security: enforce HTTPS for all external API endpoints
        if not self.apollo_base_url.startswith("https://"):
            missing.append("APOLLO_BASE_URL (must be HTTPS)")
        return missing


ENV = EnvConfig()

# ---------------------------------------------------------------------------
# ICP — Ideal Customer Profile
# ---------------------------------------------------------------------------
TARGET_COUNTRIES: List[str] = [
    "Peru",
    "Ecuador",
    "Colombia",
    "Panama",
    "Dominican Republic",
    "Guatemala",
    "El Salvador",
]

# Apollo uses ISO-3166-1 alpha-2 codes
COUNTRY_CODES: Dict[str, str] = {
    "Peru": "PE",
    "Ecuador": "EC",
    "Colombia": "CO",
    "Panama": "PA",
    "Dominican Republic": "DO",
    "Guatemala": "GT",
    "El Salvador": "SV",
}

TARGET_INDUSTRIES: List[str] = [
    "Financial Services",
    "Insurance",
    "Healthcare",
    "Logistics",
    "Retail",
    "Manufacturing",
    "Education",
    "Telecommunications",
    "Information Technology & Services",
]

# Primary: 50-1000 | Secondary: 100-2000
COMPANY_SIZE_PRIMARY = {"min": 50, "max": 1000}
COMPANY_SIZE_SECONDARY = {"min": 100, "max": 2000}

TARGET_TITLES: List[str] = [
    "CIO",
    "Chief Information Officer",
    "IT Director",
    "Director of IT",
    "IT Manager",
    "Head of Infrastructure",
    "CISO",
    "Chief Information Security Officer",
    "SOC Manager",
    "Network Manager",
    "Technology Operations Manager",
    "VP of Technology",
    "VP of IT",
    "Director of Information Security",
    "Director of Network Operations",
]

TARGET_SENIORITY: List[str] = [
    "c_suite",
    "vp",
    "director",
    "manager",
]

# ---------------------------------------------------------------------------
# Apollo Filter Strategy — Hiring & Tech Stack Signals
# ---------------------------------------------------------------------------
HIRING_KEYWORDS: List[str] = [
    "SOC analyst",
    "Security engineer",
    "Network engineer",
    "Cloud engineer",
    "Cybersecurity analyst",
    "Infrastructure engineer",
]

TECH_STACK_SIGNALS: List[str] = [
    "Fortinet",
    "Palo Alto",
    "Cisco",
    "Azure",
    "AWS",
    "Meraki",
    "SonicWall",
    "Sophos",
    "CrowdStrike",
    "Splunk",
]

# Boolean search examples for Apollo
BOOLEAN_SEARCH_TITLES: str = (
    '"CIO" OR "IT Director" OR "CISO" OR "IT Manager" '
    'OR "Head of Infrastructure" OR "SOC Manager" '
    'OR "Network Manager" OR "Technology Operations Manager"'
)

BOOLEAN_SEARCH_HIRING: str = (
    '"SOC analyst" OR "Security engineer" OR "Network engineer" '
    'OR "Cloud engineer" OR "Cybersecurity"'
)

# ---------------------------------------------------------------------------
# Lead Scoring Weights
# ---------------------------------------------------------------------------
SCORING_WEIGHTS: Dict[str, int] = {
    "hiring_security_roles": 2,
    "multiple_branch_locations": 2,
    "cloud_migration_signals": 2,
    "regulated_industry": 1,
    "firewall_siem_signals": 2,
    "expansion_news": 1,
}

SCORE_THRESHOLDS: Dict[str, tuple] = {
    "low": (0, 3),
    "medium": (4, 6),
    "high": (7, 99),
}

REGULATED_INDUSTRIES: List[str] = [
    "Financial Services",
    "Insurance",
    "Healthcare",
    "Telecommunications",
]

# ---------------------------------------------------------------------------
# Services Offered (for personalization context)
# ---------------------------------------------------------------------------
SERVICES: List[str] = [
    "Dedicated Internet",
    "SD-WAN",
    "Managed Cybersecurity",
    "AI-powered SOC Triage",
    "Network Detection & Response",
    "Firewall Modernization",
    "Connectivity bundled with value-added services",
]

COMPANY_POSITIONING: str = (
    "We help companies improve connectivity reliability, reduce SOC alert noise "
    "using AI triage, and modernize network/security infrastructure."
)

# ---------------------------------------------------------------------------
# Pipeline Stages
# ---------------------------------------------------------------------------
PIPELINE_STAGES: List[str] = [
    "new_lead",
    "contacted",
    "connection_accepted",
    "replied",
    "discovery_scheduled",
    "discovery_completed",
    "proposal_sent",
    "negotiation",
    "closed_won",
    "closed_lost",
    "opted_out",
]

# ---------------------------------------------------------------------------
# Weekly Execution Model — 15-8-1 System
# ---------------------------------------------------------------------------
DAILY_TARGETS: Dict[str, int] = {
    "new_leads_added": 20,
    "high_score_personalized": 10,
    "connection_requests_sent": 10,
    "emails_sent": 10,
}

WEEKLY_TARGETS: Dict[str, int] = {
    "conversations": 15,
    "discovery_calls": 8,
    "closed_deals": 1,
}

# ---------------------------------------------------------------------------
# Google Sheets CRM Structure
# ---------------------------------------------------------------------------
CRM_SHEET_HEADERS: List[str] = [
    "Company Name",
    "Country",
    "Industry",
    "Employee Size",
    "Estimated Revenue Range",
    "Decision Maker Name",
    "Decision Maker Title",
    "LinkedIn URL",
    "Company LinkedIn",
    "Opportunity Type",
    "Connectivity Signal",
    "Cybersecurity Signal",
    "AI Signal",
    "Urgency Score",
    "Lead Score",
    "Score Category",
    "Personalization Hook",
    "Suggested LinkedIn Message",
    "Suggested Email Message",
    "Follow-Up 1 (4 days)",
    "Follow-Up 2 (10 days)",
    "Pipeline Stage",
    "Last Contact Date",
    "Opt-Out",
    "Notes",
]

# ---------------------------------------------------------------------------
# Data Schema (JSON)
# ---------------------------------------------------------------------------
LEAD_SCHEMA: Dict[str, str] = {
    "company_name": "string",
    "country": "string",
    "industry": "string",
    "employee_size": "integer",
    "estimated_revenue_range": "string",
    "decision_maker_name": "string",
    "decision_maker_title": "string",
    "linkedin_url": "string",
    "company_linkedin": "string",
    "opportunity_type": "string",
    "connectivity_signal": "boolean",
    "cybersecurity_signal": "boolean",
    "ai_signal": "boolean",
    "urgency_score": "integer (0-10)",
    "lead_score": "integer",
    "personalization_hook": "string",
    "suggested_linkedin_message": "string (≤280 chars)",
    "suggested_email_message": "string",
    "follow_up_1": "string",
    "follow_up_2": "string",
    "pipeline_stage": "string",
    "last_contact_date": "string (ISO-8601)",
}

EXAMPLE_LEAD: Dict = {
    "company_name": "Banco Nacional de Panamá",
    "country": "Panama",
    "industry": "Financial Services",
    "employee_size": 450,
    "estimated_revenue_range": "$50M-$100M",
    "decision_maker_name": "Carlos Mendoza",
    "decision_maker_title": "CIO",
    "linkedin_url": "https://linkedin.com/in/carlosmendoza",
    "company_linkedin": "https://linkedin.com/company/banco-nacional-panama",
    "opportunity_type": "Cybersecurity + Connectivity",
    "connectivity_signal": True,
    "cybersecurity_signal": True,
    "ai_signal": False,
    "urgency_score": 8,
    "lead_score": 9,
    "personalization_hook": "Banco Nacional recently posted for 2 SOC analysts — signals growing security operations needs.",
    "suggested_linkedin_message": (
        "Carlos, banks in LATAM face rising cyber threats while managing complex branch networks. "
        "We help financial institutions reduce SOC alert noise by 70% with AI triage. "
        "Would a brief conversation make sense?"
    ),
    "suggested_email_message": (
        "Subject: Reducing SOC Alert Fatigue at Banco Nacional\n\n"
        "Hi Carlos,\n\n"
        "I noticed Banco Nacional is expanding its security team — a smart move given the "
        "threat landscape in LATAM financial services.\n\n"
        "We work with banks across the region to:\n"
        "• Reduce SOC alert noise by up to 70% using AI-powered triage\n"
        "• Modernize firewall infrastructure without service disruption\n"
        "• Bundle dedicated connectivity with managed security\n\n"
        "Would 15 minutes this week work to explore if this is relevant?\n\n"
        "Best regards"
    ),
    "follow_up_1": (
        "Hi Carlos, following up on my previous note. Financial institutions in Panama "
        "are increasingly adopting AI-driven SOC triage to handle alert volumes. "
        "Happy to share a quick case study if helpful."
    ),
    "follow_up_2": (
        "Carlos, last note from me — I wanted to share that a similar-sized bank in "
        "Colombia reduced mean-time-to-respond by 60% after implementing our AI triage. "
        "If timing is better next quarter, I'm happy to reconnect then."
    ),
    "pipeline_stage": "new_lead",
    "last_contact_date": "2026-02-18T00:00:00Z",
}
