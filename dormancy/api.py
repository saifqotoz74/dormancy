"""HTTP API and UI."""
from __future__ import annotations

from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import engine, letters
from .config import WEB
from .db import connect, init
from .rules import PROPERTY_TYPES, RULES

app = FastAPI(title="Dormancy", version="0.1.0", docs_url="/api/docs")


def db():
    conn = connect()
    init(conn)
    return conn


@app.get("/api/overview")
def overview():
    conn = db()
    data = engine.summary(conn)
    upcoming = engine.filing_cycles(conn)[:6]
    letters_pending = conn.execute("SELECT COUNT(*) c FROM items WHERE status='due_diligence'").fetchone()["c"]
    return {**data, "upcoming": upcoming, "letters_pending": letters_pending}


@app.get("/api/items")
def items(status: str | None = None, state: str | None = None, limit: int = 300):
    conn = db()
    sql = "SELECT * FROM items WHERE 1=1"
    params: list = []
    if status and status != "all":
        sql += " AND status = ?"
        params.append(status)
    if state:
        sql += " AND owner_state = ?"
        params.append(state)
    sql += " ORDER BY amount DESC LIMIT ?"
    params.append(limit)
    return {"items": [dict(r) for r in conn.execute(sql, params)], "types": PROPERTY_TYPES}


@app.get("/api/letters")
def letters_list(status: str = "all"):
    conn = db()
    sql = """SELECT l.*, i.owner, i.amount, i.owner_state, i.report_due, i.property_type
             FROM letters l JOIN items i ON i.id = l.item_id"""
    if status == "pending":
        sql += " WHERE l.sent_at IS NULL"
    elif status == "sent":
        sql += " WHERE l.sent_at IS NOT NULL AND l.responded_at IS NULL"
    sql += " ORDER BY i.report_due"
    rows = [dict(r) for r in conn.execute(sql)]
    for r in rows:
        r.pop("body", None)
    return {"letters": rows}


@app.get("/api/letters/{letter_id}")
def letter_detail(letter_id: int):
    conn = db()
    row = conn.execute(
        """SELECT l.*, i.owner, i.address, i.amount, i.owner_state, i.report_due, i.property_type, i.reference
           FROM letters l JOIN items i ON i.id=l.item_id WHERE l.id=?""", (letter_id,)).fetchone()
    if not row:
        raise HTTPException(404, "letter not found")
    return dict(row)


@app.post("/api/items/{item_id}/letter")
def make_letter(item_id: int):
    conn = db()
    try:
        return letters.create_letter(conn, item_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/letters/{letter_id}/mark")
def mark_letter(letter_id: int, payload: dict = Body(...)):
    conn = db()
    try:
        return letters.mark(conn, letter_id, payload.get("action", "sent"), payload.get("note", ""))
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/filings")
def filings():
    conn = db()
    return {"cycles": engine.filing_cycles(conn), "rules": {k: v["filing"] for k, v in RULES.items()}}


@app.get("/api/filings/{state}/naupa", response_class=PlainTextResponse)
def naupa(state: str):
    conn = db()
    return engine.naupa_csv(conn, state.upper())


@app.get("/api/rules")
def rules():
    return {
        "rules": RULES,
        "types": PROPERTY_TYPES,
        "unconfigured": engine.UNCONFIGURED,
    }


@app.post("/api/import")
async def upload(file: UploadFile, holder: str = "default"):
    conn = db()
    text = (await file.read()).decode("utf-8", "ignore")
    try:
        result = engine.import_csv(conn, text, holder)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    engine.reassess(conn)
    return result


@app.post("/api/seed")
def seed():
    conn = db()
    result = engine.seed_demo(conn)
    engine.reassess(conn)
    return result


@app.get("/api/events")
def events(limit: int = 100):
    conn = db()
    return {"events": [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))]}


@app.get("/")
def index():
    return FileResponse(Path(WEB) / "index.html")


app.mount("/static", StaticFiles(directory=str(WEB)), name="static")
