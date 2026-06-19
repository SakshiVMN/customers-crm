"""
Mock CRM customers REST API  (deploys to Render as a free web service)

Endpoints
  GET /                -> health check (also used to "warm up" a sleeping free instance)
  GET /customers       -> paginated customer records, with CDC date-window filtering

Auth
  Every /customers call must send header:  x-api-key: <API_KEY>
  API_KEY is read from the environment (set it in the Render dashboard).

CDC window (mirrors the watermark logic used by every other source)
  updatedSince  -> lower bound, EXCLUSIVE  (the watermark; default "0" = from the beginning)
  asOf          -> upper bound, INCLUSIVE  (the run's business date; default "9999-12-31")
  A row is returned when:   updatedSince < SRC_UPDATED_DT <= asOf

  Full load     :  ?updatedSince=0&asOf=2026-06-19      -> 20,012 baseline rows
  Incremental   :  ?updatedSince=2026-06-19&asOf=2026-06-20 -> the 30 new rows

Pagination
  page      -> 1-based page number (default 1)
  pageSize  -> rows per page (default 1000)
  Response includes total / totalPages / hasMore so the caller can loop pages.
"""

import os, json
from flask import Flask, request, jsonify

app = Flask(__name__)

# load the dataset once at startup (kept in memory)
with open(os.path.join(os.path.dirname(__file__), "customers.json"), encoding="utf-8") as f:
    CUSTOMERS = json.load(f)

API_KEY = os.environ.get("API_KEY", "kayali-demo-key-2026")


@app.route("/")
def root():
    return jsonify({"status": "ok", "service": "customers-crm-mock", "total": len(CUSTOMERS)})


@app.route("/customers")
def customers():
    # --- auth ---
    if request.headers.get("x-api-key") != API_KEY:
        return jsonify({"error": "missing or invalid x-api-key"}), 401

    # --- CDC date window (string compare works for ISO YYYY-MM-DD dates) ---
    updated_since = request.args.get("updatedSince", "0")
    as_of = request.args.get("asOf", "9999-12-31")
    rows = [c for c in CUSTOMERS if updated_since < c["SRC_UPDATED_DT"] <= as_of]

    # --- pagination ---
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("pageSize", 1000))
    total = len(rows)
    total_pages = max(1, (total + page_size - 1) // page_size)
    start = (page - 1) * page_size
    data = rows[start:start + page_size]

    return jsonify({
        "page": page,
        "pageSize": page_size,
        "total": total,
        "totalPages": total_pages,
        "hasMore": page < total_pages,
        "data": data,
    })


if __name__ == "__main__":
    # only used for local testing; on Render, gunicorn runs the app
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
