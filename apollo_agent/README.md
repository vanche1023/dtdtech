# Apollo Lead Generation Agent

> Production-ready, modular lead generation system powered by Apollo.io, OpenAI, and Google Sheets — designed for a LATAM-based technology consulting company.

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [ICP Definition](#icp-definition)
4. [Apollo Filter Strategy](#apollo-filter-strategy)
5. [Lead Scoring Model](#lead-scoring-model)
6. [Data Schema (JSON)](#data-schema-json)
7. [CRM Structure (Google Sheets)](#crm-structure-google-sheets)
8. [Personalization AI Module](#personalization-ai-module)
9. [Automation Architecture](#automation-architecture)
10. [Weekly Execution Model (15-8-1)](#weekly-execution-model-15-8-1)
11. [Project Structure](#project-structure)
12. [Setup & Deployment](#setup--deployment)
13. [Usage](#usage)
14. [Compliance](#compliance)
15. [Security Best Practices](#security-best-practices)

---

## Overview

This system automates B2B lead generation for a LATAM technology consulting company selling:

- **Dedicated Internet**
- **SD-WAN**
- **Managed Cybersecurity**
- **AI-powered SOC Triage**
- **Network Detection & Response**
- **Firewall Modernization**
- **Connectivity bundled with value-added services**

**Target Countries:** Peru, Ecuador, Colombia, Panama, Dominican Republic, Guatemala, El Salvador

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    DAILY PIPELINE (main.py)                  │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Step 1: Apollo API ──► Pull filtered leads                 │
│              │                                              │
│  Step 2: Clean ──► Deduplicate against CRM                  │
│              │                                              │
│  Step 3: Scoring Engine ──► Score + categorize              │
│              │                                              │
│  Step 4: OpenAI API ──► Personalize top leads               │
│              │                                              │
│  Step 5: Google Sheets ──► Push to CRM                      │
│              │                                              │
│  Step 6: Track ──► Set pipeline stage                       │
│              │                                              │
│  Step 7: Update ──► Auto-update status                      │
│                                                             │
└─────────────────────────────────────────────────────────────┘

External Services:
  • Apollo.io API  (leads data source)
  • OpenAI API     (personalization engine)
  • Google Sheets  (CRM / pipeline tracker)
```

### API Endpoints Used

| Service | Endpoint | Method | Purpose |
|---------|----------|--------|---------|
| Apollo | `/v1/mixed_people/search` | POST | Search people with ICP filters |
| Apollo | `/v1/people/match` | POST | Enrich individual person |
| Apollo | `/v1/organizations/enrich` | POST | Enrich company by domain |
| OpenAI | `/v1/chat/completions` | POST | Generate personalized outreach |
| Google Sheets | Sheets API v4 | Various | CRM read/write operations |

---

## ICP Definition

### Company Size
| Tier | Min Employees | Max Employees |
|------|--------------|---------------|
| Primary | 50 | 1,000 |
| Secondary | 100 | 2,000 |

### Target Industries
- Financial Services
- Insurance
- Healthcare
- Logistics
- Retail Chains
- Manufacturing
- Education
- Telecommunications
- IT Services

### Target Titles
- CIO / Chief Information Officer
- IT Director / Director of IT
- IT Manager
- Head of Infrastructure
- CISO / Chief Information Security Officer
- SOC Manager
- Network Manager
- Technology Operations Manager

### Target Geography
Peru, Ecuador, Colombia, Panama, Dominican Republic, Guatemala, El Salvador

---

## Apollo Filter Strategy

### Filter Configuration

**Company Size Filters:**
```
organization_num_employees_ranges: ["50,1000"]  (primary)
organization_num_employees_ranges: ["100,2000"] (secondary)
```

**Industry Filters:**
```
organization_industry_tag_ids: [
  "Financial Services", "Insurance", "Healthcare",
  "Logistics", "Retail", "Manufacturing",
  "Education", "Telecommunications",
  "Information Technology & Services"
]
```

**Title Filters:**
```
person_titles: [
  "CIO", "Chief Information Officer", "IT Director",
  "IT Manager", "Head of Infrastructure", "CISO",
  "SOC Manager", "Network Manager",
  "Technology Operations Manager"
]
```

**Seniority Filters:**
```
person_seniorities: ["c_suite", "vp", "director", "manager"]
```

### Hiring Signal Keywords
- SOC analyst
- Security engineer
- Network engineer
- Cloud engineer
- Cybersecurity analyst
- Infrastructure engineer

### Tech Stack Signals
- Fortinet, Palo Alto, Cisco
- Azure, AWS
- Meraki, SonicWall, Sophos
- CrowdStrike, Splunk

### Boolean Search Examples

**Title Search:**
```
"CIO" OR "IT Director" OR "CISO" OR "IT Manager"
OR "Head of Infrastructure" OR "SOC Manager"
OR "Network Manager" OR "Technology Operations Manager"
```

**Hiring Search:**
```
"SOC analyst" OR "Security engineer" OR "Network engineer"
OR "Cloud engineer" OR "Cybersecurity"
```

---

## Lead Scoring Model

### Scoring Weights

| Signal | Points |
|--------|--------|
| Hiring security roles | +2 |
| Multiple branch locations (≥200 employees) | +2 |
| Cloud migration signals | +2 |
| Regulated industry | +1 |
| Firewall / SIEM signals | +2 |
| Expansion news | +1 |

### Score Interpretation

| Score Range | Category | Action |
|-------------|----------|--------|
| 0–3 | Low | Add to nurture list |
| 4–6 | Medium | Personalize + outreach |
| 7+ | High | Priority outreach + discovery call |

### Python Function

```python
def score_lead(lead, signals=None):
    score = 0
    if signals is None:
        signals = detect_signals(lead)
    for signal_name, is_present in signals.items():
        if is_present and signal_name in SCORING_WEIGHTS:
            score += SCORING_WEIGHTS[signal_name]
    return score
```

### Pseudocode

```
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
```

### CRM Formula (Google Sheets)

```
=LET(
  hiring, IF(K2=TRUE, 2, 0),
  branches, IF(D2>=200, 2, 0),
  cloud, IF(M2=TRUE, 2, 0),
  regulated, IF(OR(C2="Financial Services", C2="Insurance",
                   C2="Healthcare", C2="Telecommunications"), 1, 0),
  firewall, IF(L2=TRUE, 2, 0),
  expansion, IF(K2=TRUE, 1, 0),
  score, hiring + branches + cloud + regulated + firewall + expansion,
  score
)
```

Category: `=IF(O2>=7, "High", IF(O2>=4, "Medium", "Low"))`

---

## Data Schema (JSON)

```json
{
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
  "last_contact_date": "string (ISO-8601)"
}
```

### Example Record

```json
{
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
  "connectivity_signal": true,
  "cybersecurity_signal": true,
  "ai_signal": false,
  "urgency_score": 8,
  "lead_score": 9,
  "personalization_hook": "Banco Nacional recently posted for 2 SOC analysts — signals growing security operations needs.",
  "suggested_linkedin_message": "Carlos, banks in LATAM face rising cyber threats while managing complex branch networks. We help financial institutions reduce SOC alert noise by 70% with AI triage. Would a brief conversation make sense?",
  "suggested_email_message": "Subject: Reducing SOC Alert Fatigue at Banco Nacional\n\nHi Carlos,\n\nI noticed Banco Nacional is expanding its security team — a smart move given the threat landscape in LATAM financial services.\n\nWe work with banks across the region to:\n• Reduce SOC alert noise by up to 70% using AI-powered triage\n• Modernize firewall infrastructure without service disruption\n• Bundle dedicated connectivity with managed security\n\nWould 15 minutes this week work to explore if this is relevant?\n\nBest regards",
  "follow_up_1": "Hi Carlos, following up on my previous note. Financial institutions in Panama are increasingly adopting AI-driven SOC triage to handle alert volumes. Happy to share a quick case study if helpful.",
  "follow_up_2": "Carlos, last note from me — I wanted to share that a similar-sized bank in Colombia reduced mean-time-to-respond by 60% after implementing our AI triage. If timing is better next quarter, I'm happy to reconnect then.",
  "pipeline_stage": "new_lead",
  "last_contact_date": "2026-02-18T00:00:00Z"
}
```

---

## CRM Structure (Google Sheets)

### Column Headers (25 columns)

| # | Column | Type |
|---|--------|------|
| A | Company Name | text |
| B | Country | text |
| C | Industry | text |
| D | Employee Size | number |
| E | Estimated Revenue Range | text |
| F | Decision Maker Name | text |
| G | Decision Maker Title | text |
| H | LinkedIn URL | url |
| I | Company LinkedIn | url |
| J | Opportunity Type | text |
| K | Connectivity Signal | boolean |
| L | Cybersecurity Signal | boolean |
| M | AI Signal | boolean |
| N | Urgency Score | number (0-10) |
| O | Lead Score | number |
| P | Score Category | text (High/Medium/Low) |
| Q | Personalization Hook | text |
| R | Suggested LinkedIn Message | text (≤280 chars) |
| S | Suggested Email Message | text |
| T | Follow-Up 1 (4 days) | text |
| U | Follow-Up 2 (10 days) | text |
| V | Pipeline Stage | text |
| W | Last Contact Date | datetime |
| X | Opt-Out | text (YES/empty) |
| Y | Notes | text |

---

## Personalization AI Module

### Inputs
- Industry, Title, Signals, Company Size, Country

### Outputs
1. **Personalization Hook** — 1-2 sentence insight
2. **LinkedIn Connection Message** — ≤280 characters
3. **First Message After Connection** — 3-4 sentences
4. **Cold Email** — Subject + 3 short paragraphs
5. **Follow-Up (4 days)** — 2-3 sentences
6. **Follow-Up (10 days)** — 2-3 sentences with case study reference
7. **Discovery Call Question** — One strategic opener

### Tone & Positioning
- **Tone:** Strategic, consultative, non-pushy, value-added
- **Positioning:** "We help companies improve connectivity reliability, reduce SOC alert noise using AI triage, and modernize network/security infrastructure."

### Outreach Templates

**LinkedIn Connection (≤280 chars):**
> Carlos, banks in LATAM face rising cyber threats while managing complex branch networks. We help financial institutions reduce SOC alert noise by 70% with AI triage. Would a brief conversation make sense?

**Cold Email:**
> Subject: Reducing SOC Alert Fatigue at Banco Nacional
>
> Hi Carlos,
>
> I noticed Banco Nacional is expanding its security team — a smart move given the threat landscape in LATAM financial services.
>
> We work with banks across the region to:
> • Reduce SOC alert noise by up to 70% using AI-powered triage
> • Modernize firewall infrastructure without service disruption
> • Bundle dedicated connectivity with managed security
>
> Would 15 minutes this week work to explore if this is relevant?

**Follow-Up 1 (4 days):**
> Hi Carlos, following up on my previous note. Financial institutions in Panama are increasingly adopting AI-driven SOC triage to handle alert volumes. Happy to share a quick case study if helpful.

**Follow-Up 2 (10 days):**
> Carlos, last note from me — I wanted to share that a similar-sized bank in Colombia reduced mean-time-to-respond by 60% after implementing our AI triage. If timing is better next quarter, I'm happy to reconnect then.

---

## Automation Architecture

### 7-Step Pipeline

```
Step 1: Pull filtered leads from Apollo API
         └─ apollo_client.py → ApolloClient.fetch_and_extract()

Step 2: Clean + deduplicate data
         └─ main.py → clean_and_deduplicate()

Step 3: Apply lead scoring algorithm
         └─ scoring_engine.py → score_leads()

Step 4: Call OpenAI API to generate personalization
         └─ personalization_engine.py → personalize_leads()

Step 5: Push results to Google Sheets CRM
         └─ crm_sync.py → CRMSync.push_leads()

Step 6: Track outreach stage
         └─ crm_sync.py → CRMSync.update_pipeline_stage()

Step 7: Update status automatically
         └─ crm_sync.py → CRMSync.update_last_contact()
```

### Environment Variables

```bash
# Required
export APOLLO_API_KEY="your_apollo_api_key"
export OPENAI_API_KEY="your_openai_api_key"
export GOOGLE_SHEET_ID="your_google_sheet_id"

# Optional
export GOOGLE_SHEETS_CREDENTIALS="path/to/credentials.json"
export OPENAI_MODEL="gpt-4o"
export LOG_LEVEL="INFO"
```

### Error Handling

- **HTTP retries:** Exponential backoff on 429/5xx (3 retries, 2s backoff)
- **Deduplication:** SHA-256 fingerprint per lead + CRM cross-check
- **OpenAI fallback:** Template-based personalization if API fails
- **CRM connection:** Graceful degradation with warning logs
- **Missing env vars:** Validated at startup with clear error messages

### Logging Structure

```
2026-02-18 10:00:00 [INFO] apollo_agent.client: Searching Apollo people — page=1
2026-02-18 10:00:02 [INFO] apollo_agent.scoring: Scored 20 leads — High: 5, Medium: 8, Low: 7
2026-02-18 10:00:05 [INFO] apollo_agent.personalization: Personalized lead: Carlos Mendoza (Banco Nacional)
2026-02-18 10:00:06 [INFO] apollo_agent.crm: Pushed 20 leads to CRM sheet.
2026-02-18 10:00:06 [INFO] apollo_agent.main: Pipeline completed successfully.
```

---

## Weekly Execution Model (15-8-1)

### Daily Targets

| Activity | Target |
|----------|--------|
| New leads added | 20 |
| High-score personalized | 10 |
| Connection requests sent | 10 |
| Emails sent | 10 |

### Weekly Targets

| Metric | Target |
|--------|--------|
| Conversations started | 15 |
| Discovery calls booked | 8 |
| Deals closed | 1 |

### KPI Dashboard Schema

```json
{
  "dashboard_name": "Apollo Lead Gen — 15-8-1 Weekly KPI",
  "refresh_frequency": "daily",
  "metrics": {
    "total_leads": {"source": "CRM row count"},
    "leads_by_stage": {"source": "Pipeline Stage column"},
    "leads_by_score": {"source": "Score Category column"},
    "daily_new_leads": {"target": 20},
    "daily_personalized": {"target": 10},
    "daily_connections_sent": {"target": 10},
    "daily_emails_sent": {"target": 10},
    "weekly_conversations": {"target": 15},
    "weekly_discovery_calls": {"target": 8},
    "weekly_closed_deals": {"target": 1},
    "conversion_rate_lead_to_conversation": "conversations / total_leads",
    "conversion_rate_conversation_to_discovery": "discovery_calls / conversations",
    "conversion_rate_discovery_to_close": "closed_deals / discovery_calls"
  }
}
```

### Suggested Weekly Schedule

| Day | Morning | Afternoon |
|-----|---------|-----------|
| Mon | Run pipeline (20 leads) | Send 10 connections + 10 emails |
| Tue | Run pipeline (20 leads) | Follow-up Day 1 batch |
| Wed | Run pipeline (20 leads) | Discovery calls |
| Thu | Run pipeline (20 leads) | Follow-up Day 2 batch |
| Fri | Run pipeline (20 leads) | Review KPIs + adjust filters |

---

## Project Structure

```
/apollo_agent
├── __init__.py                  # Package marker
├── config.py                    # ICP, env vars, constants, schemas
├── apollo_client.py             # Apollo API client + dedup + extraction
├── scoring_engine.py            # Lead scoring algorithm
├── personalization_engine.py    # OpenAI personalization sub-agent
├── crm_sync.py                  # Google Sheets CRM integration
├── main.py                      # Orchestrator + CLI entry point
├── requirements.txt             # Python dependencies
└── README.md                    # This file
```

---

## Setup & Deployment

### Prerequisites

- Python 3.10+
- Apollo.io API key (paid plan with People Search access)
- OpenAI API key
- Google Cloud service account with Sheets API enabled
- Google Sheet shared with the service account email

### Installation

```bash
cd apollo_agent
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Google Sheets Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → Enable Google Sheets API + Google Drive API
3. Create a Service Account → Download JSON credentials
4. Create a Google Sheet → Share it with the service account email
5. Set environment variables:

```bash
export GOOGLE_SHEETS_CREDENTIALS="/path/to/credentials.json"
export GOOGLE_SHEET_ID="your_sheet_id_from_url"
```

### Apollo.io Setup

1. Sign up at [Apollo.io](https://www.apollo.io/)
2. Go to Settings → API → Generate API key
3. Set: `export APOLLO_API_KEY="your_key"`

### OpenAI Setup

1. Get API key from [OpenAI Platform](https://platform.openai.com/)
2. Set: `export OPENAI_API_KEY="your_key"`

---

## Usage

### Full Daily Pipeline
```bash
python main.py
```

### Dry Run (no CRM push)
```bash
python main.py --dry-run
```

### Custom Lead Count
```bash
python main.py --max-leads 50 --personalize-top 20
```

### View KPI Dashboard
```bash
python main.py --status
```

### View Schema & Example
```bash
python main.py --example
```

### Cron Job (daily at 8 AM)
```bash
0 8 * * * cd /path/to/apollo_agent && /path/to/venv/bin/python main.py >> /var/log/apollo_agent.log 2>&1
```

---

## Compliance

- ✅ **Apollo API only** — No LinkedIn scraping
- ✅ **No LinkedIn TOS violations** — All data sourced via Apollo's compliant API
- ✅ **Data protection** — Credentials loaded from environment variables, never hardcoded
- ✅ **Opt-out support** — `tag_opt_out()` method marks leads and updates pipeline stage
- ✅ **GDPR awareness** — Opt-out tagging, data minimization in CRM fields
- ✅ **Rate limiting** — Polite 1-second delays between API pages, exponential backoff on errors

---

## Security Best Practices

1. **No hardcoded secrets** — All API keys loaded from `os.environ`
2. **Credential validation** — `EnvConfig.validate()` checks at startup
3. **HTTPS only** — All API calls use HTTPS endpoints
4. **Retry with backoff** — Prevents accidental DDoS on rate limits
5. **Input sanitization** — Lead data cleaned before CRM insertion
6. **Service account scoping** — Google credentials scoped to Sheets + Drive only
7. **Logging** — No secrets logged; structured logging for audit trail
8. **File permissions** — `credentials.json` should be `chmod 600`
9. **Environment isolation** — Use virtual environments; never install globally
10. **Dependency pinning** — Version ranges in `requirements.txt` prevent supply chain drift
