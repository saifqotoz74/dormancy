"""State unclaimed property rules, each with the source it came from.

Only states whose dormancy period, filing deadline and due diligence
requirement could be checked against an official source are configured here.
Anything else is reported as unconfigured rather than guessed.
"""
from __future__ import annotations

PROPERTY_TYPES = {
    "uncashed_check": "Uncashed accounts-payable check",
    "payroll": "Uncashed payroll / wages",
    "customer_credit": "Customer credit balance",
    "refund": "Unapplied refund",
    "security_deposit": "Security deposit",
}

RULES = {
    "CA": {
        "name": "California",
        "dormancy_years": {
            "uncashed_check": 3,
            "payroll": 1,
            "customer_credit": 3,
            "refund": 3,
            "security_deposit": 3,
        },
        "filing": {
            "deadline": "10-31",
            "year_offset": 0,
            "note": "General holders file a Notice Report and then a Remit Report on the cycles published each year; "
                    "the cycle is keyed to the holder's fiscal year end, not the calendar year.",
        },
        "due_diligence": {
            "threshold": 0.0,
            "window_days_before": 180,
            "note": "Due diligence is performed between 10/31 and 4/30 ahead of the report; see the SCO cycle table.",
        },
        "source": "https://www.sco.ca.gov/Files-UPD/upd_general_holders_prc_2026.pdf",
        "source_note": "SCO 2026 General Holders property report cycles (3-year dormancy for most property, 1 year for wages).",
    },
    "TX": {
        "name": "Texas",
        "dormancy_years": {
            "uncashed_check": 3,
            "payroll": 3,
            "customer_credit": 3,
            "refund": 3,
            "security_deposit": 3,
        },
        "filing": {
            "deadline": "11-01",
            "year_offset": 0,
            "note": "Annual report due before November 1 for property that reached dormancy as of the prior June 30.",
        },
        "due_diligence": {
            "threshold": 50.0,
            "window_days_before": 60,
            "note": "Written notice to the owner at their last known address before reporting.",
        },
        "source": "https://tcss.legis.texas.gov/Docs/PR/htm/PR.72.htm",
        "source_note": "Texas Property Code 72.101: property presumed abandoned after three years.",
    },
    "FL": {
        "name": "Florida",
        "dormancy_years": {
            "uncashed_check": 5,
            "payroll": 5,
            "customer_credit": 5,
            "refund": 5,
            "security_deposit": 5,
        },
        "filing": {
            "deadline": "04-30",
            "year_offset": 1,
            "note": "Florida is not a November filing state: reports are due by April 30 for property that reached dormancy "
                    "during the prior calendar year.",
        },
        "due_diligence": {
            "threshold": 50.0,
            "window_days_before": 90,
            "note": "For property of $50 or more, written notice 90 to 180 days before filing (Fla. Stat. 717.117(2)).",
        },
        "source": "https://flsenate.gov/Laws/Statutes/2026/717.102",
        "source_note": "Fla. Stat. 717.102 (5-year default dormancy) and 717.117 (due diligence, $50 threshold, 90-180 days).",
    },
}

# States a finance team is likely to hold property for, kept visible so the gap
# is obvious rather than silently ignored.
UNCONFIGURED = ["NY", "IL", "PA", "OH", "GA", "NC", "NJ", "MA", "WA", "AZ", "CO", "VA", "MD", "MI", "MN", "TN", "MO", "IN", "WI", "OR"]
