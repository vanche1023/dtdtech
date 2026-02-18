"""
Apollo Lead Generation Agent — Personalization Engine
======================================================
AI-powered personalization sub-agent using OpenAI API.

Inputs:  Industry, Title, Signals, Company Size, Country
Outputs:
  • 280-char LinkedIn connection message
  • First message after connection
  • Cold email version
  • Follow-up after 4 days
  • Follow-up after 10 days
  • Discovery call question

Tone: Strategic, consultative, non-pushy, value-added.
"""

import json
import logging
from typing import Any, Dict, List, Optional

import openai

from config import ENV, COMPANY_POSITIONING, SERVICES

logger = logging.getLogger("apollo_agent.personalization")


# ---------------------------------------------------------------------------
# OpenAI Client Setup
# ---------------------------------------------------------------------------

def _get_openai_client() -> openai.OpenAI:
    """Return configured OpenAI client. Raises if key is missing."""
    if not ENV.openai_api_key:
        raise ValueError("OPENAI_API_KEY is required for personalization.")
    return openai.OpenAI(api_key=ENV.openai_api_key)


# ---------------------------------------------------------------------------
# Prompt Builder
# ---------------------------------------------------------------------------

def _sanitize_field(value: Any, max_length: int = 200) -> str:
    """
    Sanitize a lead field before injecting into an LLM prompt.
    Strips control characters, truncates, and removes potential prompt injection markers.
    """
    if value is None:
        return "Unknown"
    text = str(value).strip()
    # Remove characters that could be used for prompt injection
    text = text.replace("---", "").replace("```", "").replace("\\n", " ")
    # Remove any system/user/assistant role markers
    for marker in ["<|system|>", "<|user|>", "<|assistant|>", "[INST]", "[/INST]"]:
        text = text.replace(marker, "")
    return text[:max_length]


def _build_personalization_prompt(lead: Dict[str, Any]) -> str:
    """Build the system + user prompt for the personalization agent."""

    services_list = "\n".join(f"  • {s}" for s in SERVICES)

    signal_summary_parts = []
    if lead.get("cybersecurity_signal"):
        signal_summary_parts.append("cybersecurity hiring or tech signals detected")
    if lead.get("connectivity_signal"):
        signal_summary_parts.append("connectivity / network expansion signals detected")
    if lead.get("ai_signal"):
        signal_summary_parts.append("AI / automation interest signals detected")
    signal_summary = "; ".join(signal_summary_parts) if signal_summary_parts else "no strong signals detected"

    # Sanitize all lead-sourced fields to prevent prompt injection
    s_company = _sanitize_field(lead.get("company_name"))
    s_industry = _sanitize_field(lead.get("industry"))
    s_country = _sanitize_field(lead.get("country"))
    s_size = _sanitize_field(lead.get("employee_size"), max_length=20)
    s_name = _sanitize_field(lead.get("decision_maker_name"))
    s_title = _sanitize_field(lead.get("decision_maker_title"))
    s_opp = _sanitize_field(lead.get("opportunity_type", "General IT"))
    s_score = _sanitize_field(lead.get("lead_score", 0), max_length=10)
    s_cat = _sanitize_field(lead.get("score_category", "low"), max_length=10)

    return f"""You are a B2B outreach personalization agent for a LATAM technology consulting company.

Company positioning: {COMPANY_POSITIONING}

Services offered:
{services_list}

Lead context:
  Company: {s_company}
  Industry: {s_industry}
  Country: {s_country}
  Employee size: {s_size}
  Decision maker: {s_name}
  Title: {s_title}
  Opportunity type: {s_opp}
  Signals: {signal_summary}
  Lead score: {s_score} ({s_cat})

---
Generate the following in JSON format (all values as strings):

1. "personalization_hook" — A 1-2 sentence insight about why this lead is a good fit.
2. "linkedin_connection_message" — Max 280 characters. Strategic, consultative, non-pushy.
3. "first_message_after_connection" — 3-4 sentences. Value-first, reference their industry/signals.
4. "cold_email" — Subject line + body. Professional, concise, 3 short paragraphs max.
5. "follow_up_4_days" — Brief follow-up referencing original outreach. 2-3 sentences.
6. "follow_up_10_days" — Final follow-up with a case study reference or data point. 2-3 sentences.
7. "discovery_call_question" — One strategic question to open a discovery call.

Rules:
- Tone: strategic, consultative, non-pushy, value-added
- Never use aggressive sales language
- Reference the lead's industry, country, or signals when possible
- Keep LinkedIn message under 280 characters strictly
- Write in English (the decision maker likely speaks English in a business context)
- If the lead is in a regulated industry, mention compliance/regulatory awareness

Return ONLY valid JSON with the 7 keys above. No markdown, no explanation."""


# ---------------------------------------------------------------------------
# Personalization Function
# ---------------------------------------------------------------------------

def personalize_lead(lead: Dict[str, Any]) -> Dict[str, str]:
    """
    Call OpenAI to generate personalized outreach content for a single lead.

    Returns dict with keys:
        personalization_hook, linkedin_connection_message,
        first_message_after_connection, cold_email,
        follow_up_4_days, follow_up_10_days, discovery_call_question
    """
    client = _get_openai_client()
    prompt = _build_personalization_prompt(lead)

    try:
        response = client.chat.completions.create(
            model=ENV.openai_model,
            messages=[
                {"role": "system", "content": "You are a B2B outreach personalization expert for LATAM markets."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=1200,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content
        result = json.loads(content)

        # Enforce 280-char limit on LinkedIn message
        linkedin_msg = result.get("linkedin_connection_message", "")
        if len(linkedin_msg) > 280:
            result["linkedin_connection_message"] = linkedin_msg[:277] + "..."

        logger.info(
            "Personalized lead: %s (%s)",
            lead.get("decision_maker_name", "?"),
            lead.get("company_name", "?"),
        )
        return result

    except json.JSONDecodeError as exc:
        logger.error("Failed to parse OpenAI response as JSON: %s", exc)
        return _fallback_personalization(lead)
    except openai.APIError as exc:
        logger.error("OpenAI API error: %s", exc)
        return _fallback_personalization(lead)
    except Exception as exc:
        logger.error("Unexpected error in personalization: %s", exc)
        return _fallback_personalization(lead)


def personalize_leads(leads: List[Dict[str, Any]], top_n: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    Personalize a batch of leads. Optionally limit to top_n highest-scored.

    Merges personalization fields back into each lead dict.
    """
    target = leads[:top_n] if top_n else leads
    logger.info("Personalizing %d leads...", len(target))

    for lead in target:
        personalization = personalize_lead(lead)
        lead["personalization_hook"] = personalization.get("personalization_hook", "")
        lead["suggested_linkedin_message"] = personalization.get("linkedin_connection_message", "")
        lead["suggested_email_message"] = personalization.get("cold_email", "")
        lead["follow_up_1"] = personalization.get("follow_up_4_days", "")
        lead["follow_up_2"] = personalization.get("follow_up_10_days", "")
        lead["_first_message_after_connection"] = personalization.get("first_message_after_connection", "")
        lead["_discovery_call_question"] = personalization.get("discovery_call_question", "")

    return leads


# ---------------------------------------------------------------------------
# Fallback (template-based, no API needed)
# ---------------------------------------------------------------------------

def _fallback_personalization(lead: Dict[str, Any]) -> Dict[str, str]:
    """Template-based fallback when OpenAI is unavailable."""
    name = lead.get("decision_maker_name", "").split()[0] if lead.get("decision_maker_name") else "there"
    company = lead.get("company_name", "your company")
    industry = lead.get("industry", "your industry")
    country = lead.get("country", "LATAM")

    return {
        "personalization_hook": (
            f"{company} in {industry} ({country}) shows signals aligned with our connectivity "
            f"and cybersecurity solutions."
        ),
        "linkedin_connection_message": (
            f"Hi {name}, I work with {industry} companies in {country} to improve network "
            f"reliability and reduce security alert noise. Would love to connect."
        )[:280],
        "first_message_after_connection": (
            f"Thanks for connecting, {name}. I noticed {company} is in {industry} — "
            f"we help similar organizations modernize their network and security infrastructure. "
            f"Would a brief conversation make sense?"
        ),
        "cold_email": (
            f"Subject: Improving Network & Security Infrastructure at {company}\n\n"
            f"Hi {name},\n\n"
            f"I work with {industry} companies across {country} to improve connectivity "
            f"reliability and reduce SOC alert noise using AI-powered triage.\n\n"
            f"Would 15 minutes this week work to explore if this is relevant for {company}?\n\n"
            f"Best regards"
        ),
        "follow_up_4_days": (
            f"Hi {name}, following up on my previous message. Companies in {industry} "
            f"are increasingly modernizing their security operations. Happy to share insights."
        ),
        "follow_up_10_days": (
            f"{name}, last note — a similar company in {country} reduced alert response time "
            f"by 60% with our AI triage solution. If timing is better later, happy to reconnect."
        ),
        "discovery_call_question": (
            f"What's the biggest challenge {company} faces today in managing network "
            f"security across your locations?"
        ),
    }
