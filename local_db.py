"""
Local fallback database for Bangladesh e-passport fees and document requirements.
Used by the PassportFeeScraper tool when the live portal cannot be reached.

Fee figures follow the 2026 official structure quoted in the assignment.
All amounts are in BDT and include the 15% VAT line item is applied on top
in the Fee Calculator agent (so these numbers are pre-VAT base fees as
published by DIP / passport.gov.bd).
"""

LOCAL_DB = {
    "fees_2026": {
        "48_pages": {
            "5_years": {"regular": 4025, "express": 6325, "super_express": 8625},
            "10_years": {"regular": 5750, "express": 8050, "super_express": 10350},
        },
        "64_pages": {
            "5_years": {"regular": 6325, "express": 8625, "super_express": 12075},
            "10_years": {"regular": 8050, "express": 10350, "super_express": 13800},
        },
    },
    "delivery_times": {
        "regular": "21 working days",
        "express": "10 working days",
        "super_express": "2 working days",
    },
    "required_docs": {
        "adult": ["NID Card", "Application Summary", "Payment Slip", "3R Photo"],
        "minor_under_18": [
            "Birth Registration (English)",
            "Parents' NID",
            "3R Photo",
            "Application Summary",
            "Payment Slip",
        ],
        "senior_over_65": [
            "NID Card",
            "Application Summary",
            "Payment Slip",
            "3R Photo",
        ],
        "government_staff": [
            "NID Card",
            "NOC (No Objection Certificate)",
            "GO (Government Order) if on official duty",
            "Application Summary",
            "Payment Slip",
        ],
        "private_sector": [
            "NID Card",
            "Profession Proof / Employer Certificate",
            "Application Summary",
            "Payment Slip",
        ],
        "student": [
            "NID Card or Birth Registration",
            "Student ID",
            "Application Summary",
            "Payment Slip",
        ],
        "name_change": ["Marriage Certificate / Affidavit"],
    },
    "policy_rules": {
        "under_18": {
            "allowed_validity_years": [5],
            "required_id": "Birth Registration (English)",
            "note": "Minors below 18 cannot apply for a 10-year passport.",
        },
        "between_18_and_65": {
            "allowed_validity_years": [5, 10],
            "required_id": "NID",
            "note": "Adults choose between 5-year and 10-year validity freely.",
        },
        "over_65": {
            "allowed_validity_years": [5],
            "required_id": "NID",
            "note": "Senior citizens above 65 are issued 5-year passports only.",
        },
    },
}

VAT_RATE = 0.15
