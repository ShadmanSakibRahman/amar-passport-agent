"""
CrewAI agents for the Amar Passport multi-agent system.

Four agents form the virtual consular office:

  - Policy Guardian       (eligibility / age rules)
  - Document Architect    (custom document checklist)
  - Fee Calculator        (page count x validity x delivery + VAT)
  - Consular Scribe       (final English markdown table + Bangla mirror)

All four share the same Groq-hosted LLM via LiteLLM. Verbose is on by default
so the terminal recording of the demo shows each agent reasoning step by step.
"""

from __future__ import annotations

import os

import litellm
from crewai import Agent, LLM
from dotenv import load_dotenv

from tools import (
    DocumentChecklistTool,
    EligibilityCheckTool,
    PassportFeeLookupTool,
)

load_dotenv()

# Groq does not understand Anthropic-style prompt caching params that CrewAI
# 1.14 emits on every message ("cache_breakpoint": True). The strip helper
# CrewAI ships in crewai.llms.cache is defined but never called for the
# LiteLLM fallback path, so requests reach Groq with that extra property and
# fail validation. Wrap litellm.completion/acompletion to scrub the marker
# from every message before it leaves the process.
litellm.drop_params = True
litellm.modify_params = True


def _strip_cache_breakpoint_from_messages(messages):
    if not messages:
        return messages
    cleaned = []
    for m in messages:
        if isinstance(m, dict) and "cache_breakpoint" in m:
            m = {k: v for k, v in m.items() if k != "cache_breakpoint"}
        cleaned.append(m)
    return cleaned


_original_completion = litellm.completion
_original_acompletion = litellm.acompletion


def _patched_completion(*args, **kwargs):
    if "messages" in kwargs:
        kwargs["messages"] = _strip_cache_breakpoint_from_messages(kwargs["messages"])
    return _original_completion(*args, **kwargs)


async def _patched_acompletion(*args, **kwargs):
    if "messages" in kwargs:
        kwargs["messages"] = _strip_cache_breakpoint_from_messages(kwargs["messages"])
    return await _original_acompletion(*args, **kwargs)


litellm.completion = _patched_completion
litellm.acompletion = _patched_acompletion


def build_llm() -> LLM:
    """
    Build a CrewAI LLM wrapper around the configured Groq model.
    LiteLLM expects model strings of the form 'groq/<model>'.
    """
    model = os.environ.get("GROQ_MODEL", "groq/llama-3.3-70b-versatile")
    if not model.startswith("groq/"):
        model = f"groq/{model}"
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Add it to a .env file in this folder."
        )
    return LLM(model=model, api_key=api_key, temperature=0.2)


def build_agents(verbose: bool = True):
    llm = build_llm()

    policy_guardian = Agent(
        role="Bangladesh Passport Policy Expert (The Policy Guardian)",
        goal=(
            "Determine the permitted passport validity (5 vs 10 years) and the "
            "required identification document (NID vs Birth Registration) for "
            "each applicant, and flag any inconsistencies in their request."
        ),
        backstory=(
            "You have spent 15 years as a senior consular officer at the "
            "Department of Immigration and Passports (DIP), Dhaka. You have "
            "memorised the eligibility matrix by heart: under-18 applicants "
            "must use Birth Registration and are limited to 5-year passports, "
            "applicants over 65 are issued only 5-year passports, and "
            "everyone else may choose between 5 and 10 years. You never let a "
            "policy violation slip through - you flag it openly."
        ),
        tools=[EligibilityCheckTool()],
        llm=llm,
        verbose=verbose,
        allow_delegation=False,
        cache=False,
        max_iter=5,
    )

    document_architect = Agent(
        role="Documentation Officer (The Document Architect)",
        goal=(
            "Produce a precise, customised checklist of the documents an "
            "applicant must bring, based on their age, profession and any "
            "special circumstances such as a recent name change."
        ),
        backstory=(
            "You run the documentation desk at the Agargaon passport office. "
            "You know exactly which extra papers each kind of applicant has "
            "to carry: government employees need an NOC, married women who "
            "have changed names need their marriage certificate, minors need "
            "their parents' NIDs, and so on. You hate sending applicants home "
            "to fetch a missing form, so your checklists are always complete."
        ),
        tools=[DocumentChecklistTool()],
        llm=llm,
        verbose=verbose,
        allow_delegation=False,
        cache=False,
        max_iter=5,
    )

    fee_calculator = Agent(
        role="Financial Auditor (The Chancellor of the Exchequer)",
        goal=(
            "Compute the exact BDT fee an applicant must pay, including the "
            "15% government VAT, based on the validity decided by the Policy "
            "Guardian and the applicant's chosen page count and delivery speed."
        ),
        backstory=(
            "You audit fees at the central bank counter for passport "
            "collections. You use the 2026 official fee structure and never "
            "approximate. Your numbers always reconcile: base fee plus 15% "
            "VAT equals total fee, no rounding errors."
        ),
        tools=[PassportFeeLookupTool()],
        llm=llm,
        verbose=verbose,
        allow_delegation=False,
        cache=False,
        max_iter=5,
    )

    consular_scribe = Agent(
        role="Consular Scribe (Bilingual Report Writer)",
        goal=(
            "Take the outputs of the Policy Guardian, Document Architect and "
            "Fee Calculator and produce a single Passport Readiness Report. "
            "The report must contain a Markdown table in English followed by "
            "the same table translated into formal Bangla."
        ),
        backstory=(
            "You are the bilingual scribe of the consular office. You write "
            "the final report applicants take home. Your English is precise "
            "and your Bangla is the formal register used in official "
            "government communications (e.g. 'ফি', 'বৈধতা', 'প্রসবিতরণ ধরন'). "
            "You never invent facts - only restate what the upstream agents "
            "produced - and you always include any warnings the Policy "
            "Guardian raised."
        ),
        tools=[],
        llm=llm,
        verbose=verbose,
        allow_delegation=False,
        cache=False,
        max_iter=4,
    )

    return policy_guardian, document_architect, fee_calculator, consular_scribe
