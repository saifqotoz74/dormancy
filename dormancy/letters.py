"""Statutory due diligence notice, generated per item."""
from __future__ import annotations

from datetime import date

from .db import now
from .rules import PROPERTY_TYPES, RULES


def build_letter(conn, item_id: int) -> dict:
    row = conn.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise ValueError("item not found")
    item = dict(row)
    rule = RULES.get(item["owner_state"])
    if not rule:
        raise ValueError(f"{item['owner_state']} is not configured; the notice text depends on state law")
    window = rule["due_diligence"]
    body = f"""**Notice of unclaimed property**

To: {item['owner']}
{item['address'] or ''}

Our records show that we are holding property due to you: a {PROPERTY_TYPES.get(item['property_type'], item['property_type']).lower()} of ${item['amount']:,.2f}, reference {item['reference'] or 'n/a'}, with a last activity date of {item['last_activity'] or item['issue_date']}.

Under {rule['name']} unclaimed property law, this property will be presumed abandoned on {item['dormancy_date']} and, if you do not respond, reported and remitted to the {rule['name']} unclaimed property administrator after {item['report_due']}. {window['note']}

If you believe you are entitled to this property, contact us at the address or email below with the reference above and we will release it to you.

Issued: {date.today().isoformat()}
"""
    return {"item_id": item_id, "state": item["owner_state"], "body": body, "sent_at": None}


def create_letter(conn, item_id: int, actor: str = "analyst") -> dict:
    existing = conn.execute("SELECT id FROM letters WHERE item_id=?", (item_id,)).fetchone()
    if existing:
        return {"id": existing["id"], "existing": True}
    built = build_letter(conn, item_id)
    cur = conn.execute(
        "INSERT INTO letters (item_id, state, body, created_at) VALUES (?,?,?,?)",
        (item_id, built["state"], built["body"], now()),
    )
    conn.execute(
        "INSERT INTO events (ts, actor, action, entity, detail) VALUES (?,?,?,?,?)",
        (now(), actor, "letter.create", f"item:{item_id}", built["state"]),
    )
    conn.commit()
    return {"id": cur.lastrowid, "existing": False, **built}


def mark(conn, letter_id: int, action: str, note: str = "", actor: str = "analyst") -> dict:
    if action not in {"sent", "responded", "returned"}:
        raise ValueError("action must be sent, responded or returned")
    row = conn.execute("SELECT * FROM letters WHERE id=?", (letter_id,)).fetchone()
    if not row:
        raise ValueError("letter not found")
    if action == "sent":
        conn.execute("UPDATE letters SET sent_at=? WHERE id=?", (now(), letter_id))
    else:
        conn.execute("UPDATE letters SET responded_at=?, response=? WHERE id=?", (now(), note or action, letter_id))
        if action == "responded":
            conn.execute("UPDATE items SET status='claimed', note=? WHERE id=?", ("owner responded", row["item_id"]))
    conn.execute(
        "INSERT INTO events (ts, actor, action, entity, detail) VALUES (?,?,?,?,?)",
        (now(), actor, f"letter.{action}", f"letter:{letter_id}", note),
    )
    conn.commit()
    return {"id": letter_id, "action": action}
