"""
Apollo Lead Generation Agent — Apollo API Client
==================================================
Handles all interactions with the Apollo.io REST API:
  • People search with ICP filters
  • Company enrichment
  • Deduplication
  • Rate-limit-aware retries
  • Structured lead extraction

Compliance: Uses Apollo API only — no LinkedIn scraping.
"""

import time
import hashlib
import logging
from typing import Any, Dict, List, Optional, Set

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import (
    ENV,
    TARGET_COUNTRIES,
    COUNTRY_CODES,
    TARGET_INDUSTRIES,
    TARGET_TITLES,
    TARGET_SENIORITY,
    COMPANY_SIZE_PRIMARY,
    HIRING_KEYWORDS,
    TECH_STACK_SIGNALS,
)

logger = logging.getLogger("apollo_agent.client")

# ---------------------------------------------------------------------------
# HTTP Session with retry strategy
# ---------------------------------------------------------------------------

def _build_session() -> requests.Session:
    """Create a requests session with exponential-backoff retries."""
    session = requests.Session()
    retries = Retry(
        total=ENV.max_retries,
        backoff_factor=ENV.retry_backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
    )
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("https://", adapter)
    # NOTE: Only HTTPS is mounted. No HTTP adapter to prevent accidental
    # plaintext transmission of API keys if base_url is misconfigured.
    return session


# ---------------------------------------------------------------------------
# Apollo API Client
# ---------------------------------------------------------------------------

class ApolloClient:
    """Production-grade Apollo.io API client."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or ENV.apollo_api_key
        if not self.api_key:
            raise ValueError(
                "APOLLO_API_KEY is required. Set it as an environment variable."
            )
        self.base_url = ENV.apollo_base_url
        self.session = _build_session()
        self._seen_ids: Set[str] = set()
        logger.info("ApolloClient initialized (base_url=%s)", self.base_url)

    # -- helpers ----------------------------------------------------------

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Cache-Control": "no-cache",
        }

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a POST request against Apollo API with API key in body."""
        if not self.base_url.startswith("https://"):
            raise ValueError("Apollo base URL must use HTTPS to protect API key in transit.")
        url = f"{self.base_url}/{endpoint}"
        # Apollo API requires api_key in the request body (their documented pattern).
        # We use a shallow copy to avoid mutating the caller's dict.
        safe_payload = {**payload, "api_key": self.api_key}
        try:
            resp = self.session.post(
                url,
                json=safe_payload,
                headers=self._headers(),
                timeout=ENV.request_timeout,
            )
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.HTTPError as exc:
            # Redact response body to avoid leaking sensitive data in logs
            status = getattr(exc.response, "status_code", "unknown")
            logger.error("Apollo API HTTP error (status=%s): %s", status, exc)
            raise
        except requests.exceptions.RequestException as exc:
            logger.error("Apollo API request failed: %s", exc)
            raise

    # -- deduplication ----------------------------------------------------

    @staticmethod
    def _lead_fingerprint(person: Dict) -> str:
        """Generate a deterministic fingerprint for dedup."""
        raw = (
            f"{person.get('first_name', '')}"
            f"{person.get('last_name', '')}"
            f"{person.get('organization', {}).get('name', '')}"
        ).lower().strip()
        return hashlib.sha256(raw.encode()).hexdigest()

    def _is_duplicate(self, person: Dict) -> bool:
        fp = self._lead_fingerprint(person)
        if fp in self._seen_ids:
            return True
        self._seen_ids.add(fp)
        return False

    # -- search -----------------------------------------------------------

    def search_people(
        self,
        *,
        page: int = 1,
        per_page: int = 25,
        countries: Optional[List[str]] = None,
        industries: Optional[List[str]] = None,
        titles: Optional[List[str]] = None,
        seniority: Optional[List[str]] = None,
        min_employees: Optional[int] = None,
        max_employees: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Search Apollo People API with ICP filters.

        Returns raw API response including `people` list and `pagination`.
        """
        payload: Dict[str, Any] = {
            "page": page,
            "per_page": per_page,
        }

        # Geography
        resolved_countries = countries or TARGET_COUNTRIES
        payload["person_locations"] = resolved_countries

        # Industry
        if industries or TARGET_INDUSTRIES:
            payload["organization_industry_tag_ids"] = industries or TARGET_INDUSTRIES

        # Titles
        if titles or TARGET_TITLES:
            payload["person_titles"] = titles or TARGET_TITLES

        # Seniority
        if seniority or TARGET_SENIORITY:
            payload["person_seniorities"] = seniority or TARGET_SENIORITY

        # Company size
        _min = min_employees or COMPANY_SIZE_PRIMARY["min"]
        _max = max_employees or COMPANY_SIZE_PRIMARY["max"]
        payload["organization_num_employees_ranges"] = [f"{_min},{_max}"]

        logger.info(
            "Searching Apollo people — page=%d, per_page=%d, countries=%s",
            page, per_page, resolved_countries,
        )
        return self._post("mixed_people/search", payload)

    def search_people_all_pages(
        self,
        max_pages: int = 5,
        per_page: int = 25,
        **kwargs,
    ) -> List[Dict]:
        """Paginate through Apollo search results, deduplicating as we go."""
        all_leads: List[Dict] = []
        for page_num in range(1, max_pages + 1):
            data = self.search_people(page=page_num, per_page=per_page, **kwargs)
            people = data.get("people", [])
            if not people:
                logger.info("No more results at page %d — stopping.", page_num)
                break
            for person in people:
                if not self._is_duplicate(person):
                    all_leads.append(person)
            pagination = data.get("pagination", {})
            total_pages = pagination.get("total_pages", 1)
            if page_num >= total_pages:
                break
            time.sleep(1)  # polite rate limiting
        logger.info("Collected %d unique leads across %d pages.", len(all_leads), page_num)
        return all_leads

    # -- enrichment -------------------------------------------------------

    def enrich_person(self, person_id: str) -> Dict[str, Any]:
        """Enrich a single person record by Apollo ID."""
        return self._post("people/match", {"id": person_id})

    def enrich_company(self, domain: str) -> Dict[str, Any]:
        """Enrich a company by domain."""
        return self._post("organizations/enrich", {"domain": domain})

    # -- structured extraction --------------------------------------------

    @staticmethod
    def extract_lead(person: Dict) -> Dict[str, Any]:
        """
        Transform raw Apollo person record into our canonical lead schema.
        """
        org = person.get("organization", {}) or {}
        employment = person.get("employment_history", []) or []

        # Detect signals from org keywords / tech stack
        org_keywords = " ".join([
            org.get("short_description", ""),
            org.get("industry", ""),
            " ".join(org.get("keywords", []) or []),
        ]).lower()

        connectivity_signal = any(
            kw in org_keywords for kw in ["internet", "connectivity", "wan", "sd-wan", "network"]
        )
        cybersecurity_signal = any(
            kw in org_keywords
            for kw in ["security", "firewall", "siem", "soc", "cyber", "fortinet", "palo alto"]
        )
        ai_signal = any(
            kw in org_keywords for kw in ["ai", "machine learning", "artificial intelligence", "automation"]
        )

        tech_stack = [t.lower() for t in (org.get("technologies", []) or [])]
        if any(t in tech_stack for t in ["fortinet", "palo alto", "cisco", "sonicwall"]):
            cybersecurity_signal = True

        return {
            "company_name": org.get("name", ""),
            "country": person.get("country", ""),
            "industry": org.get("industry", ""),
            "employee_size": org.get("estimated_num_employees", 0),
            "estimated_revenue_range": org.get("annual_revenue_printed", ""),
            "decision_maker_name": f"{person.get('first_name', '')} {person.get('last_name', '')}".strip(),
            "decision_maker_title": person.get("title", ""),
            "linkedin_url": person.get("linkedin_url", ""),
            "company_linkedin": org.get("linkedin_url", ""),
            "opportunity_type": "",
            "connectivity_signal": connectivity_signal,
            "cybersecurity_signal": cybersecurity_signal,
            "ai_signal": ai_signal,
            "urgency_score": 0,
            "lead_score": 0,
            "personalization_hook": "",
            "suggested_linkedin_message": "",
            "suggested_email_message": "",
            "follow_up_1": "",
            "follow_up_2": "",
            "pipeline_stage": "new_lead",
            "last_contact_date": "",
        }

    def fetch_and_extract(self, max_pages: int = 5, per_page: int = 25, **kwargs) -> List[Dict]:
        """Full pipeline: search → deduplicate → extract structured leads."""
        raw_people = self.search_people_all_pages(max_pages=max_pages, per_page=per_page, **kwargs)
        leads = [self.extract_lead(p) for p in raw_people]
        logger.info("Extracted %d structured leads.", len(leads))
        return leads
