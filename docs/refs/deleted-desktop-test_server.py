"""Minimal Flask server to serve gjp_web.html + API for testing."""
from __future__ import annotations
import json, os
from flask import Flask, request, jsonify, send_from_directory

app = Flask(__name__, static_folder="static", static_url_path="")

# ── API proxy ──────────────────────────────────────────
from erp_store import ErpStore
store = ErpStore()

def _login():
    """Simple login: return a demo token."""
    return jsonify({"ok": True, "token": "demo-token", "user": "demo"})

def _sales_analysis():
    dim = request.args.get("dim", "partner")
    period = request.args.get("period", "month")
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    rows, totals = store.analysis_summary(
        kind="sales", period=period, dim=dim,
        date_from=date_from, date_to=date_to
    )
    return jsonify({"ok": True, "dim": dim, "rows": rows, "totals": totals})

# Register routes
app.add_url_rule("/api/login", "_login", _login, methods=["POST"])
app.add_url_rule("/api/erp/analysis/sales", "_sales_analysis", _sales_analysis)

@app.route("/gjp_web.html")
def index():
    return send_from_directory("static", "gjp_web.html")

@app.route("/api/<path:subpath>", methods=["GET", "POST", "PUT", "DELETE"])
def catch_all(subpath):
    return jsonify({"ok": False, "error": f"Not implemented: {subpath}"}), 501

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8765, debug=True)
