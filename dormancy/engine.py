"""Dormancy determination, due diligence windows and filing cycles."""
from __future__ import annotations

import csv
import io
import random
from datetime import date, datetime, timedelta

from .db import now
from .rules import PROPERTY_TYPES, RULES, UNCONFIGURED


def _parse(value: str | None) -> date | None:
    if not value:
        return None
    text = str(value).strip()[:10]
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _deadline(year: int, mmdd: str) -> date:
    month, day = (int(x) for x in mmdd.split("-"))
    return date(year, month, day)


def assess(item: dict, today: date | None = None) -> dict:
    """Work out dormancy date, report deadline and status for one item."""
    today = today or date.today()
    state = (item.get("owner_state") or "").strip().upper()
    ptype = (item.get("property_type") or "uncashed_check").strip()
    rule = RULES.get(state)
    last = _parse(item.get("last_activity")) or _parse(item.get("issue_date"))
    amount = float(item.get("amount") or 0)

    result = {
        "state": state,
        "configured": bool(rule),
        "dormancy_date": None,
        "report_due": None,
        "due_diligence_window": None,
        "status": "active",
        "reason": "",
    }
    if not rule:
        result["status"] = "unconfigured"
        result["reason"] = (
            f"{state or 'no state'} is not configured; dormancy period must be checked against the state's statute "
            "before reporting."
        )
        return result
    if not last:
        result["status"] = "needs_date"
        result["reason"] = "no last-activity or issue date on the item"
        return result

    years = rule["dormancy_years"].get(ptype, 3)
    dormant_on = last.replace(year=last.year + years)
    result["dormancy_date"] = dormant_on.isoformat()

    filing_mmdd = rule["filing"]["deadline"]
    offset = int(rule["filing"].get("year_offset", 0))
    # The filing deadline for the year in which the property is reported.
    # Florida reports property that reached dormancy in the prior calendar year,
    # so its deadline sits one year after the dormancy date.
    due = _deadline(dormant_on.year + offset, filing_mmdd)
    if due < dormant_on:
        due = _deadline(dormant_on.year + 1, filing_mmdd)
    result["report_due"] = due.isoformat()

    dd = rule["due_diligence"]
    window_start = due - timedelta(days=dd["window_days_before"] + 90)
    window_end = due - timedelta(days=dd["window_days_before"])
    result["due_diligence_window"] = f"{window_start.isoformat()}..{window_end.isoformat()}"
    result["due_diligence_required"] = amount >= float(dd["threshold"])

    if today < dormant_on:
        result["status"] = "active"
        result["reason"] = f"dormant on {dormant_on.isoformat()} ({years}-year period, {rule['name']})"
    elif today < due:
        if result["due_diligence_required"] and today >= window_start:
            result["status"] = "due_diligence"
            result["reason"] = f"send the statutory notice before {window_end.isoformat()}"
        else:
            result["status"] = "dormant"
            result["reason"] = f"reportable on {due.isoformat()}"
    else:
        result["status"] = "overdue"
        result["reason"] = f"report was due {due.isoformat()}"
    return result


def import_csv(conn, text: str, holder: str = "default") -> dict:
    reader = csv.DictReader(io.StringIO(text))
    mapping = {k.strip().lower(): k for k in (reader.fieldnames or [])}
    required = {"owner", "amount"}
    if not required.issubset(set(mapping)):
        raise ValueError("the file needs at least an 'owner' and an 'amount' column")
    inserted, skipped = 0, 0
    for row in reader:
        get = lambda *names: next((row[mapping[n]] for n in names if n in mapping), "")
        owner = (get("owner", "name") or "").strip()
        amount_raw = (get("amount") or "0").replace("$", "").replace(",", "")
        try:
            amount = round(float(amount_raw), 2)
        except ValueError:
            skipped += 1
            continue
        if not owner:
            skipped += 1
            continue
        item = {
            "holder": (get("holder") or holder).strip() or holder,
            "owner": owner,
            "owner_state": (get("state", "owner_state") or "").strip().upper(),
            "address": (get("address") or "").strip(),
            "property_type": (get("type", "property_type") or "uncashed_check").strip().lower().replace(" ", "_"),
            "amount": amount,
            "issue_date": (get("issue_date", "date", "check_date") or "").strip(),
            "last_activity": (get("last_activity", "last_transaction") or "").strip(),
            "reference": (get("reference", "check_number", "id") or "").strip(),
        }
        if item["property_type"] not in PROPERTY_TYPES:
            item["property_type"] = "uncashed_check"
        result = assess(item)
        cur = conn.execute(
            """INSERT OR IGNORE INTO items (holder, owner, owner_state, address, property_type, amount, issue_date,
               last_activity, reference, dormancy_date, report_due, status, note, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                item["holder"], item["owner"], item["owner_state"], item["address"], item["property_type"],
                item["amount"], item["issue_date"], item["last_activity"], item["reference"],
                result["dormancy_date"], result["report_due"], result["status"],
                result["reason"], now(),
            ),
        )
        if cur.rowcount:
            inserted += 1
        else:
            skipped += 1
    conn.commit()
    return {"inserted": inserted, "skipped": skipped}


def reassess(conn) -> int:
    rows = conn.execute("SELECT * FROM items").fetchall()
    changed = 0
    for row in rows:
        result = assess(dict(row))
        conn.execute(
            "UPDATE items SET dormancy_date=?, report_due=?, status=?, note=? WHERE id=?",
            (result["dormancy_date"], result["report_due"], result["status"], result["reason"], row["id"]),
        )
        changed += 1
    conn.commit()
    return changed


def summary(conn) -> dict:
    rows = [dict(r) for r in conn.execute("SELECT * FROM items")]
    by_state: dict[str, dict] = {}
    for r in rows:
        state = r["owner_state"] or "??"
        bucket = by_state.setdefault(state, {"state": state, "items": 0, "amount": 0.0, "reportable": 0, "reportable_amount": 0.0})
        bucket["items"] += 1
        bucket["amount"] = round(bucket["amount"] + r["amount"], 2)
        if r["status"] in ("dormant", "due_diligence", "overdue"):
            bucket["reportable"] += 1
            bucket["reportable_amount"] = round(bucket["reportable_amount"] + r["amount"], 2)
    totals = {
        "items": len(rows),
        "amount": round(sum(r["amount"] for r in rows), 2),
        "reportable": round(sum(r["amount"] for r in rows if r["status"] in ("dormant", "due_diligence", "overdue")), 2),
        "unconfigured": round(sum(r["amount"] for r in rows if r["status"] == "unconfigured"), 2),
    }
    statuses: dict[str, int] = {}
    for r in rows:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
    return {
        "totals": totals,
        "by_state": sorted(by_state.values(), key=lambda b: -b["amount"]),
        "statuses": statuses,
        "rules": {k: {"name": v["name"], "source": v["source"], "deadline": v["filing"]["deadline"],
                      "dormancy": v["dormancy_years"], "due_diligence": v["due_diligence"]} for k, v in RULES.items()},
        "unconfigured_states": UNCONFIGURED,
    }


def filing_cycles(conn) -> list[dict]:
    rows = conn.execute(
        """SELECT owner_state AS state, report_due, COUNT(*) n, ROUND(SUM(amount),2) amount
           FROM items WHERE report_due IS NOT NULL AND status IN ('dormant','due_diligence','overdue')
           GROUP BY owner_state, report_due ORDER BY report_due"""
    ).fetchall()
    out = []
    for r in rows:
        rule = RULES.get(r["state"], {})
        out.append({
            "state": r["state"],
            "state_name": rule.get("name", r["state"]),
            "due": r["report_due"],
            "items": r["n"],
            "amount": r["amount"],
            "cycle": str(r["report_due"])[:4],
            "deadline_note": rule.get("filing", {}).get("note", ""),
        })
    return out


def naupa_csv(conn, state: str | None = None) -> str:
    """A NAUPA-style flat file: the columns states ask for, in the usual order."""
    sql = """SELECT * FROM items WHERE status IN ('dormant','due_diligence','overdue')"""
    params = []
    if state:
        sql += " AND owner_state = ?"
        params.append(state)
    sql += " ORDER BY owner_state, owner"
    rows = conn.execute(sql, params).fetchall()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["state", "property_type", "owner_name", "owner_address", "amount", "date_last_activity",
                     "date_dormant", "report_due", "reference"])
    for r in rows:
        writer.writerow([r["owner_state"], r["property_type"], r["owner"], r["address"], f"{r['amount']:.2f}",
                         r["last_activity"] or r["issue_date"], r["dormancy_date"], r["report_due"], r["reference"]])
    return buf.getvalue()


def seed_demo(conn, holder: str = "Northline Logistics") -> dict:
    rng = random.Random(11)
    owners = [
        ("Ridgeway Supply Co.", "CA", "1440 7th St, Oakland, CA"),
        ("Bayline Freight", "CA", "88 Embarcadero, San Francisco, CA"),
        ("Halstead Parts", "TX", "2200 Congress Ave, Austin, TX"),
        ("Gulf Coast Industrial", "TX", "910 Ship Channel Rd, Houston, TX"),
        ("Sunbelt Staffing", "FL", "400 Brickell Ave, Miami, FL"),
        ("Coral Equipment", "FL", "77 Orange Ave, Orlando, FL"),
        ("M. Delgado", "CA", "312 Valencia St, San Francisco, CA"),
        ("T. Whitfield", "TX", "18 Elm St, Dallas, TX"),
        ("R. Okafor", "FL", "9 Bay St, Tampa, FL"),
        ("Kestrel Analytics", "NY", "500 5th Ave, New York, NY"),
    ]
    types = ["uncashed_check", "payroll", "customer_credit", "refund", "security_deposit"]
    rows = []
    today = date.today()
    for i in range(160):
        owner, state, address = rng.choice(owners)
        ptype = rng.choice(types)
        years_back = rng.choice([0.5, 1, 2, 3, 4, 5, 6, 7])
        issued = today - timedelta(days=int(years_back * 365) + rng.randint(0, 120))
        amount = round(rng.choice([rng.uniform(35, 480), rng.uniform(500, 4200)]), 2)
        rows.append({
            "holder": holder,
            "owner": owner,
            "state": state,
            "address": address,
            "type": ptype,
            "amount": amount,
            "issue_date": issued.isoformat(),
            "last_activity": issued.isoformat(),
            "reference": f"CHK-{20000 + i}",
        })
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    result = import_csv(conn, buf.getvalue(), holder=holder)
    conn.execute(
        "INSERT INTO events (ts, actor, action, entity, detail) VALUES (?,?,?,?,?)",
        (now(), "seed", "seed.demo", holder, str(result)),
    )
    conn.commit()
    return result
