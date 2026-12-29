"""python -m dormancy <command>"""
from __future__ import annotations

import argparse
import json
import sys

from . import engine
from .db import connect, init


def _conn():
    conn = connect()
    init(conn)
    return conn


def cmd_seed(args):
    conn = _conn()
    print(json.dumps(engine.seed_demo(conn), indent=2))


def cmd_import(args):
    conn = _conn()
    text = open(args.file, encoding="utf-8").read() if args.file != "-" else sys.stdin.read()
    print(json.dumps(engine.import_csv(conn, text, args.holder), indent=2))


def cmd_report(args):
    conn = _conn()
    s = engine.summary(conn)
    print(f"items: {s['totals']['items']}  held: ${s['totals']['amount']:,.2f}  reportable: ${s['totals']['reportable']:,.2f}")
    print(f"unconfigured states: ${s['totals']['unconfigured']:,.2f}")
    for row in s["by_state"]:
        print(f"  {row['state']:<3} {row['items']:>4} items  ${row['amount']:>12,.2f}  reportable ${row['reportable_amount']:>11,.2f}")
    for c in engine.filing_cycles(conn):
        print(f"  filing {c['state']} due {c['due']}  {c['items']} items  ${c['amount']:,.2f}")


def cmd_naupa(args):
    conn = _conn()
    print(engine.naupa_csv(conn, args.state))


def cmd_serve(args):
    import uvicorn

    uvicorn.run("dormancy.api:app", host=args.host, port=args.port)


def main(argv=None):
    p = argparse.ArgumentParser(prog="dormancy")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("seed"); s.set_defaults(func=cmd_seed)
    s = sub.add_parser("import"); s.add_argument("file"); s.add_argument("--holder", default="default"); s.set_defaults(func=cmd_import)
    s = sub.add_parser("report"); s.set_defaults(func=cmd_report)
    s = sub.add_parser("naupa"); s.add_argument("--state"); s.set_defaults(func=cmd_naupa)
    s = sub.add_parser("serve"); s.add_argument("--host", default="127.0.0.1"); s.add_argument("--port", type=int, default=8000); s.set_defaults(func=cmd_serve)
    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
