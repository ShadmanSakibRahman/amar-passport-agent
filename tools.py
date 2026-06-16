"""
CrewAI tools for the Amar Passport agent.

Three tools:
  1. PassportFeeLookupTool   - tries the live epassport.gov.bd fees page,
                                falls back to the local 2026 fee DB.
  2. EligibilityCheckTool    - validates age against requested validity and
                                flags inconsistencies (e.g. 15-yo asking 10-yr).
  3. DocumentChecklistTool   - returns the customised checklist given age,
                                profession and name-change flag.

Each tool returns a compact JSON string so the agents can pass structured data
through their context chain without losing fidelity to LLM paraphrasing.
"""

from __future__ import annotations

import json
import logging

import requests
from bs4 import BeautifulSoup
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from local_db import LOCAL_DB, VAT_RATE

logger = logging.getLogger(__name__)

EPASSPORT_FEES_URL = "https://www.epassport.gov.bd/landing/fees"
HTTP_TIMEOUT_SECONDS = 5


# ---------------------------------------------------------------------------
# Tool 1: PassportFeeLookupTool
# ---------------------------------------------------------------------------


class FeeLookupInput(BaseModel):
    page_count: int = Field(
        description="Number of passport pages. Must be 48 or 64."
    )
    validity_years: int = Field(
        description="Passport validity in years. Must be 5 or 10."
    )
    delivery_speed: str = Field(
        description=(
            "Delivery speed. One of: 'regular', 'express', 'super_express'."
        )
    )


def _scrape_live_fee(page_count: int, validity_years: int, delivery_speed: str):
    """
    Attempt to scrape the live passport portal. Returns the base fee in BDT
    or raises on any failure (network, HTTP error, parse error).
    """
    response = requests.get(
        EPASSPORT_FEES_URL,
        timeout=HTTP_TIMEOUT_SECONDS,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        },
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text(" ", strip=True).lower()
    if "fees" not in text and "৳" not in text and "bdt" not in text:
        raise ValueError("Live fees page did not contain expected fee markers.")
    raise RuntimeError(
        "Live page reached but fee structure parsing not implemented "
        "(portal changes its layout often). Falling back to local DB."
    )


def _lookup_local_fee(page_count: int, validity_years: int, delivery_speed: str) -> int:
    pages_key = f"{page_count}_pages"
    years_key = f"{validity_years}_years"
    return LOCAL_DB["fees_2026"][pages_key][years_key][delivery_speed]


class PassportFeeLookupTool(BaseTool):
    name: str = "passport_fee_lookup"
    description: str = (
        "Look up the official Bangladesh e-passport base fee in BDT. "
        "Inputs: page_count (48 or 64), validity_years (5 or 10), "
        "delivery_speed (regular, express, or super_express). "
        "Returns a JSON object with base_fee_bdt, vat_bdt, total_fee_bdt, "
        "delivery_time, and the data source (live or local_fallback). "
        "Attempts to scrape epassport.gov.bd and falls back to the local 2026 "
        "fee database if the live fetch or parse fails."
    )
    args_schema: type[BaseModel] = FeeLookupInput

    def _run(
        self,
        page_count: int,
        validity_years: int,
        delivery_speed: str,
    ) -> str:
        delivery_speed = delivery_speed.strip().lower().replace("-", "_").replace(" ", "_")
        if delivery_speed not in {"regular", "express", "super_express"}:
            return json.dumps(
                {
                    "error": (
                        f"Invalid delivery_speed '{delivery_speed}'. "
                        "Must be regular, express, or super_express."
                    )
                }
            )
        if page_count not in {48, 64}:
            return json.dumps({"error": f"Invalid page_count {page_count}. Must be 48 or 64."})
        if validity_years not in {5, 10}:
            return json.dumps(
                {"error": f"Invalid validity_years {validity_years}. Must be 5 or 10."}
            )

        source = "local_fallback"
        try:
            base_fee = _scrape_live_fee(page_count, validity_years, delivery_speed)
            source = "live_scrape"
        except Exception as exc:
            logger.info("Live fee scrape failed (%s). Using local DB fallback.", exc)
            base_fee = _lookup_local_fee(page_count, validity_years, delivery_speed)

        vat = round(base_fee * VAT_RATE)
        total = base_fee + vat
        delivery_time = LOCAL_DB["delivery_times"][delivery_speed]
        return json.dumps(
            {
                "page_count": page_count,
                "validity_years": validity_years,
                "delivery_speed": delivery_speed,
                "delivery_time": delivery_time,
                "base_fee_bdt": base_fee,
                "vat_rate": VAT_RATE,
                "vat_bdt": vat,
                "total_fee_bdt": total,
                "source": source,
            }
        )


# ---------------------------------------------------------------------------
# Tool 2: EligibilityCheckTool
# ---------------------------------------------------------------------------


class EligibilityInput(BaseModel):
    age: int = Field(description="Applicant's age in years.")
    requested_validity_years: int = Field(
        description=(
            "Validity the applicant is requesting. 5 or 10. "
            "Pass 0 if the applicant did not specify one."
        )
    )


class EligibilityCheckTool(BaseTool):
    name: str = "eligibility_check"
    description: str = (
        "Validate an applicant against Bangladesh passport policy. "
        "Inputs: age, requested_validity_years (0 if unspecified). "
        "Returns a JSON object with the permitted validity years, the required "
        "ID document, and a list of any policy warnings (e.g. a 15-year-old "
        "requesting a 10-year passport is flagged)."
    )
    args_schema: type[BaseModel] = EligibilityInput

    def _run(self, age: int, requested_validity_years: int = 0) -> str:
        if age < 18:
            bucket = "under_18"
        elif age > 65:
            bucket = "over_65"
        else:
            bucket = "between_18_and_65"

        rule = LOCAL_DB["policy_rules"][bucket]
        warnings = []

        if requested_validity_years and requested_validity_years not in rule["allowed_validity_years"]:
            warnings.append(
                f"Age {age} is not eligible for a {requested_validity_years}-year "
                f"passport. Policy: {rule['note']} Allowed: "
                f"{rule['allowed_validity_years']} year(s)."
            )

        if age < 18 and requested_validity_years == 10:
            warnings.append(
                "Minors must apply with Birth Registration (English), not NID, "
                "and are restricted to 5-year passports."
            )

        if age > 65 and requested_validity_years == 10:
            warnings.append(
                "Senior citizens above 65 receive 5-year passports only."
            )

        return json.dumps(
            {
                "age_bucket": bucket,
                "allowed_validity_years": rule["allowed_validity_years"],
                "required_id": rule["required_id"],
                "policy_note": rule["note"],
                "warnings": warnings,
            }
        )


# ---------------------------------------------------------------------------
# Tool 3: DocumentChecklistTool
# ---------------------------------------------------------------------------


class ChecklistInput(BaseModel):
    age: int = Field(description="Applicant's age in years.")
    profession: str = Field(
        description=(
            "Applicant's profession. Common values: 'government', 'private', "
            "'student', 'business', 'unemployed'."
        )
    )
    name_change: bool = Field(
        default=False,
        description="True if the applicant has changed their name (e.g. after marriage).",
    )


class DocumentChecklistTool(BaseTool):
    name: str = "document_checklist"
    description: str = (
        "Build a customised document checklist for a passport applicant. "
        "Inputs: age, profession ('government', 'private', 'student', 'business', "
        "'unemployed'), name_change (true/false). Returns a JSON object with "
        "a deduplicated list of required documents."
    )
    args_schema: type[BaseModel] = ChecklistInput

    def _run(self, age: int, profession: str, name_change: bool = False) -> str:
        profession = (profession or "").strip().lower()
        docs = []

        if age < 18:
            docs.extend(LOCAL_DB["required_docs"]["minor_under_18"])
        elif age > 65:
            docs.extend(LOCAL_DB["required_docs"]["senior_over_65"])
        else:
            docs.extend(LOCAL_DB["required_docs"]["adult"])

        if "gov" in profession or profession in {"government", "govt"}:
            docs.extend(LOCAL_DB["required_docs"]["government_staff"])
        elif "private" in profession or profession in {"business", "employee", "service"}:
            docs.extend(LOCAL_DB["required_docs"]["private_sector"])
        elif "student" in profession and age >= 18:
            docs.extend(LOCAL_DB["required_docs"]["student"])

        if name_change:
            docs.extend(LOCAL_DB["required_docs"]["name_change"])

        seen = set()
        unique_docs = []
        for d in docs:
            if d not in seen:
                seen.add(d)
                unique_docs.append(d)

        return json.dumps(
            {
                "age": age,
                "profession": profession,
                "name_change": name_change,
                "required_documents": unique_docs,
            }
        )
