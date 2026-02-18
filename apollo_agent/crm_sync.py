"""
Apollo Lead Generation Agent — CRM Sync (Google Sheets)
========================================================
Manages the CRM-ready Google Sheets structure:
  • Initialize sheet with headers
  • Push new leads
  • Update pipeline stages
  • Track outreach status
  • Tag opt-outs
  • Read existing leads for dedup

Uses Google Sheets API v4 via gspread + service account credentials.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import gspread
from google.oauth2.service_account import Credentials

from config import ENV, CRM_SHEET_HEADERS, PIPELINE_STAGES

logger = logging.getLogger("apollo_agent.crm")

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


# ---------------------------------------------------------------------------
# Google Sheets Client
# ---------------------------------------------------------------------------

class CRMSync:
    """Google Sheets CRM integration."""

    def __init__(
        self,
        credentials_path: Optional[str] = None,
        sheet_id: Optional[str] = None,
    ):
        self.credentials_path = credentials_path or ENV.google_sheets_credentials_path
        self.sheet_id = sheet_id or ENV.google_sheet_id
        self._client: Optional[gspread.Client] = None
        self._sheet: Optional[gspread.Spreadsheet] = None
        self._worksheet: Optional[gspread.Worksheet] = None

    # -- connection -------------------------------------------------------

    def connect(self) -> None:
        """Authenticate and open the target spreadsheet."""
        if not self.sheet_id:
            raise ValueError("GOOGLE_SHEET_ID is required. Set it as an environment variable.")
        try:
            creds = Credentials.from_service_account_file(
                self.credentials_path, scopes=SCOPES
            )
            self._client = gspread.authorize(creds)
            self._sheet = self._client.open_by_key(self.sheet_id)
            self._worksheet = self._sheet.sheet1
            logger.info("Connected to Google Sheet: %s", self.sheet_id)
        except FileNotFoundError:
            logger.error(
                "Credentials file not found: %s. "
                "Set GOOGLE_SHEETS_CREDENTIALS env var to the correct path.",
                self.credentials_path,
            )
            raise
        except Exception as exc:
            logger.error("Failed to connect to Google Sheets: %s", exc)
            raise

    # -- initialization ---------------------------------------------------

    def initialize_sheet(self) -> None:
        """Write CRM headers to row 1 if the sheet is empty."""
        self._ensure_connected()
        existing = self._worksheet.row_values(1)
        if not existing:
            self._worksheet.update("A1", [CRM_SHEET_HEADERS])
            logger.info("Initialized CRM sheet with %d headers.", len(CRM_SHEET_HEADERS))
        else:
            logger.info("Sheet already has headers — skipping initialization.")

    # -- write leads ------------------------------------------------------

    def push_leads(self, leads: List[Dict[str, Any]]) -> int:
        """
        Append leads to the CRM sheet.

        Returns the number of rows written.
        """
        self._ensure_connected()
        rows = []
        for lead in leads:
            row = self._lead_to_row(lead)
            rows.append(row)

        if rows:
            self._worksheet.append_rows(rows, value_input_option="USER_ENTERED")
            logger.info("Pushed %d leads to CRM sheet.", len(rows))
        return len(rows)

    def push_lead(self, lead: Dict[str, Any]) -> None:
        """Append a single lead."""
        self.push_leads([lead])

    # -- update pipeline --------------------------------------------------

    def update_pipeline_stage(self, row_number: int, stage: str) -> None:
        """Update the pipeline stage for a specific row."""
        if stage not in PIPELINE_STAGES:
            logger.warning("Unknown pipeline stage: %s", stage)
        self._ensure_connected()
        # Pipeline Stage is column V (index 22 in headers)
        col_index = CRM_SHEET_HEADERS.index("Pipeline Stage") + 1
        self._worksheet.update_cell(row_number, col_index, stage)
        logger.info("Updated row %d pipeline stage to '%s'.", row_number, stage)

    def update_last_contact(self, row_number: int) -> None:
        """Set last contact date to now for a specific row."""
        self._ensure_connected()
        col_index = CRM_SHEET_HEADERS.index("Last Contact Date") + 1
        now = datetime.now(timezone.utc).isoformat()
        self._worksheet.update_cell(row_number, col_index, now)

    def tag_opt_out(self, row_number: int) -> None:
        """Mark a lead as opted out."""
        self._ensure_connected()
        opt_out_col = CRM_SHEET_HEADERS.index("Opt-Out") + 1
        self._worksheet.update_cell(row_number, opt_out_col, "YES")
        self.update_pipeline_stage(row_number, "opted_out")
        logger.info("Tagged row %d as opted out.", row_number)

    # -- read existing leads (for dedup) ----------------------------------

    def get_existing_companies(self) -> List[str]:
        """Return list of company names already in the sheet."""
        self._ensure_connected()
        col_index = CRM_SHEET_HEADERS.index("Company Name") + 1
        values = self._worksheet.col_values(col_index)
        return [v.strip().lower() for v in values[1:] if v.strip()]

    def get_all_leads(self) -> List[Dict[str, str]]:
        """Return all leads as list of dicts."""
        self._ensure_connected()
        records = self._worksheet.get_all_records()
        return records

    # -- KPI dashboard data -----------------------------------------------

    def get_pipeline_summary(self) -> Dict[str, int]:
        """Count leads per pipeline stage."""
        self._ensure_connected()
        col_index = CRM_SHEET_HEADERS.index("Pipeline Stage") + 1
        values = self._worksheet.col_values(col_index)[1:]  # skip header
        summary: Dict[str, int] = {}
        for v in values:
            stage = v.strip() if v.strip() else "unknown"
            summary[stage] = summary.get(stage, 0) + 1
        return summary

    def get_score_distribution(self) -> Dict[str, int]:
        """Count leads per score category."""
        self._ensure_connected()
        col_index = CRM_SHEET_HEADERS.index("Score Category") + 1
        values = self._worksheet.col_values(col_index)[1:]
        dist: Dict[str, int] = {}
        for v in values:
            cat = v.strip().lower() if v.strip() else "unscored"
            dist[cat] = dist.get(cat, 0) + 1
        return dist

    # -- helpers ----------------------------------------------------------

    def _ensure_connected(self) -> None:
        if self._worksheet is None:
            self.connect()

    @staticmethod
    def _safe_str(value: Any, max_length: int = 5000) -> str:
        """Safely convert a value to string, truncating to prevent API errors."""
        text = str(value) if value is not None else ""
        return text[:max_length]

    @staticmethod
    def _lead_to_row(lead: Dict[str, Any]) -> List[str]:
        """Convert a lead dict to a row list matching CRM_SHEET_HEADERS order."""
        now = datetime.now(timezone.utc).isoformat()
        _s = CRMSync._safe_str
        return [
            _s(lead.get("company_name", "")),
            _s(lead.get("country", "")),
            _s(lead.get("industry", "")),
            _s(lead.get("employee_size", "")),
            _s(lead.get("estimated_revenue_range", "")),
            _s(lead.get("decision_maker_name", "")),
            _s(lead.get("decision_maker_title", "")),
            _s(lead.get("linkedin_url", ""), max_length=500),
            _s(lead.get("company_linkedin", ""), max_length=500),
            _s(lead.get("opportunity_type", "")),
            _s(lead.get("connectivity_signal", False)),
            _s(lead.get("cybersecurity_signal", False)),
            _s(lead.get("ai_signal", False)),
            _s(lead.get("urgency_score", 0)),
            _s(lead.get("lead_score", 0)),
            _s(lead.get("score_category", "")),
            _s(lead.get("personalization_hook", "")),
            _s(lead.get("suggested_linkedin_message", ""), max_length=300),
            _s(lead.get("suggested_email_message", "")),
            _s(lead.get("follow_up_1", "")),
            _s(lead.get("follow_up_2", "")),
            _s(lead.get("pipeline_stage", "new_lead")),
            _s(lead.get("last_contact_date") or now),
            "",  # Opt-Out (empty by default)
            "",  # Notes
        ]
