"""
CrewAI tasks for the Amar Passport multi-agent system.

The chain (with context passing):

  policy_task  -----+
                    +----> fee_task --+
                                      +----> report_task (final)
  checklist_task --+-------------------+

The Policy Guardian decides validity first. The Fee Calculator receives the
policy decision as context so it cannot use a validity the rules forbid.
The Document Architect runs in parallel on the same applicant profile.
Finally the Consular Scribe synthesises everything into a bilingual report.
"""

from __future__ import annotations

from crewai import Crew, Process, Task


def _profile_summary(profile: dict) -> str:
    return (
        f"- Age: {profile.get('age')}\n"
        f"- Profession: {profile.get('profession')}\n"
        f"- Page count requested: {profile.get('page_count')}\n"
        f"- Validity requested (years): {profile.get('validity_years')}\n"
        f"- Delivery speed: {profile.get('delivery_speed')}\n"
        f"- ID document available: {profile.get('id_document')}\n"
        f"- Recent name change: {profile.get('name_change', False)}\n"
        f"- City: {profile.get('city', 'N/A')}\n"
        f"- Free-form notes: {profile.get('notes', '')}"
    )


def build_crew(agents, profile: dict, verbose: bool = True) -> Crew:
    policy_guardian, document_architect, fee_calculator, consular_scribe = agents

    profile_block = _profile_summary(profile)

    policy_task = Task(
        description=(
            "An applicant has approached the consular office with this profile:\n\n"
            f"{profile_block}\n\n"
            "Use the eligibility_check tool with their age and requested validity. "
            "Decide the FINAL validity years they are permitted (5 or 10). If the "
            "applicant asked for a validity the rules forbid, OVERRIDE it to the "
            "allowed value and record the override as a warning. Decide which ID "
            "document they must use (NID or Birth Registration)."
        ),
        expected_output=(
            "A JSON-style block with these exact keys: "
            "final_validity_years (int), required_id (string), age_bucket (string), "
            "warnings (list of strings), policy_note (string). "
            "Do not add extra commentary outside the block."
        ),
        agent=policy_guardian,
    )

    checklist_task = Task(
        description=(
            "Build the document checklist for this applicant:\n\n"
            f"{profile_block}\n\n"
            "Use the document_checklist tool. Pass profession verbatim and use the "
            "name_change flag from the profile. Return the deduplicated list of "
            "documents they must carry on appointment day."
        ),
        expected_output=(
            "A JSON-style block with key 'required_documents' (a list of strings). "
            "Do not add extra commentary outside the block."
        ),
        agent=document_architect,
    )

    fee_task = Task(
        description=(
            "Calculate the fee for this applicant:\n\n"
            f"{profile_block}\n\n"
            "Use the FINAL validity years from the Policy Guardian's output (in your "
            "context) - NOT the validity the applicant originally requested if the "
            "Guardian overrode it. Call the passport_fee_lookup tool with page_count, "
            "the final validity_years, and the delivery speed. Return the base fee, "
            "the 15% VAT amount, the total fee, the delivery time, and the data "
            "source (live_scrape or local_fallback)."
        ),
        expected_output=(
            "A JSON-style block with keys: base_fee_bdt, vat_bdt, total_fee_bdt, "
            "delivery_time, source. Do not add extra commentary outside the block."
        ),
        agent=fee_calculator,
        context=[policy_task],
    )

    report_task = Task(
        description=(
            "Compose the final Passport Readiness Report for the applicant.\n\n"
            f"Original profile:\n{profile_block}\n\n"
            "Use ONLY the facts emitted by the Policy Guardian, Document Architect "
            "and Fee Calculator (available in your context). Do NOT invent numbers "
            "or documents. The report must contain, in this order:\n\n"
            "1. A short one-paragraph English summary (2-3 sentences) addressed to "
            "the applicant.\n"
            "2. A Markdown table in English with these rows: Validity, Delivery "
            "Type, Page Count, Base Fee (BDT), VAT 15% (BDT), Total Fee (BDT), "
            "Documents Needed, Required ID, Warnings, Data Source.\n"
            "3. A horizontal rule.\n"
            "4. A heading 'বাংলা সংস্করণ' followed by the same table translated "
            "into formal Bangla. Row labels in Bangla: বৈধতা, প্রসবিতরণ ধরন, "
            "পৃষ্ঠা সংখ্যা, মূল ফি (টাকা), ভ্যাট ১৫% (টাকা), মোট ফি (টাকা), "
            "প্রয়োজনীয় কাগজপত্র, প্রয়োজনীয় পরিচয়পত্র, সতর্কতা, তথ্যের উৎস.\n"
            "If the Warnings list is empty, write 'নেই' in Bangla and 'None' in "
            "English - do not skip the row."
        ),
        expected_output=(
            "A markdown document containing exactly: the English summary paragraph, "
            "the English markdown table, a '---' line, the Bangla heading, and the "
            "Bangla markdown table. No extra preamble or sign-off."
        ),
        agent=consular_scribe,
        context=[policy_task, checklist_task, fee_task],
    )

    crew = Crew(
        agents=[policy_guardian, document_architect, fee_calculator, consular_scribe],
        tasks=[policy_task, checklist_task, fee_task, report_task],
        process=Process.sequential,
        verbose=verbose,
    )
    return crew
