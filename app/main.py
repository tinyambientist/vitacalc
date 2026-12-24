"""VitaCalc: a small nutrition calculator API.

ESOF401 final project "From Code to Production". The service is small on
purpose: the project is about packaging, deploying and observing it.
"""

import html
import logging
import os
import time
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app import calc
from app.logging_setup import configure_logging

# Name shown on the web page and in every log line. It is configuration, so
# it comes from the environment (set in docker-compose.yml), not from the code.
OWNER = os.getenv("VITACALC_OWNER", "")

configure_logging(owner=OWNER)
log = logging.getLogger("vitacalc")

app = FastAPI(
    title=f"VitaCalc - {OWNER}" if OWNER else "VitaCalc",
    version="1.0.0",
    description="Body mass index, daily energy and macronutrient calculator.",
)

# The web page and its font. The page only calls the endpoints below.
STATIC = Path(__file__).parent / "static"
PAGE = (STATIC / "index.html").read_text(encoding="utf-8").replace("{{owner}}", html.escape(OWNER))
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# --- Metrics (read by Prometheus from /metrics) -------------------------------

REQUESTS = Counter(
    "vitacalc_http_requests_total",
    "Number of HTTP requests handled, by method, route and status code.",
    ["method", "path", "status"],
)
DURATION = Histogram(
    "vitacalc_http_request_duration_seconds",
    "Time spent handling an HTTP request, by method and route.",
    ["method", "path"],
    # Most answers take between 0.1 and 1 ms. The default buckets start at 5 ms,
    # so every request would land in the first one and the graph would be flat.
    buckets=(0.0001, 0.00025, 0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.5, 1),
)

# Docker and Prometheus call these every few seconds; logging them would hide real requests.
QUIET_PATHS = {"/health", "/metrics"}


@app.middleware("http")
async def observe_request(request: Request, call_next):
    """Runs for every request: counts it, measures its time and writes one log line."""

    if request.url.path.startswith("/static/"):
        return await call_next(request)  # the font of the web page is not a request to the API

    started = time.perf_counter()
    error = None
    try:
        response = await call_next(request)
    except Exception as exc:
        # An endpoint crashed. Answer with 500 and keep the error for the log.
        error = exc
        response = JSONResponse({"detail": "Internal Server Error"}, status_code=500)
    seconds = time.perf_counter() - started

    # Use the route template ("/bmi"), not the raw URL, as the metric label:
    # unknown URLs must not create an unlimited number of time series.
    route = request.scope.get("route")
    path = route.path if route is not None else "other"
    status = response.status_code

    if path != "/metrics":
        REQUESTS.labels(request.method, path, str(status)).inc()
        DURATION.labels(request.method, path).observe(seconds)

    if path not in QUIET_PATHS:
        if status >= 500:
            level, message = logging.ERROR, "request failed"
        elif status >= 400:
            level, message = logging.WARNING, "request rejected"
        else:
            level, message = logging.INFO, "request completed"
        log.log(
            level,
            message,
            exc_info=error,
            extra={
                "fields": {
                    "method": request.method,
                    "path": request.url.path,
                    "query": request.url.query,
                    "status": status,
                    "duration_ms": round(seconds * 1000, 2),
                }
            },
        )
    return response


# --- Service endpoints --------------------------------------------------------


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index():
    """The web page with the calculators."""

    return PAGE


@app.get("/health")
def health():
    """Health check: answers as long as the process can serve requests."""

    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
def metrics():
    """Current metric values in the text format that Prometheus scrapes."""

    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# --- Calculations -------------------------------------------------------------

Weight = Annotated[
    float,
    Query(
        ge=calc.WEIGHT_KG_RANGE[0],
        le=calc.WEIGHT_KG_RANGE[1],
        description="Body weight in kilograms",
    ),
]
Height = Annotated[
    float,
    Query(
        ge=calc.HEIGHT_CM_RANGE[0],
        le=calc.HEIGHT_CM_RANGE[1],
        description="Height in centimetres",
    ),
]
Age = Annotated[
    int,
    Query(ge=calc.AGE_RANGE[0], le=calc.AGE_RANGE[1], description="Age in years"),
]
TargetKcal = Annotated[
    int,
    Query(
        ge=calc.TARGET_KCAL_RANGE[0],
        le=calc.TARGET_KCAL_RANGE[1],
        description="Daily energy target in kcal",
    ),
]


@app.get("/bmi")
def bmi(weight_kg: Weight, height_cm: Height):
    """Body mass index and its WHO class."""

    value = calc.body_mass_index(weight_kg, height_cm)
    return {
        "bmi": round(value, 1),
        "category": calc.classify_bmi(value),
        "source": calc.SOURCE_BMI,
    }


@app.get("/energy")
def energy(
    sex: calc.Sex,
    age: Age,
    weight_kg: Weight,
    height_cm: Height,
    activity: calc.Activity,
):
    """Resting energy (Mifflin-St Jeor) and total daily energy (resting x PAL)."""

    resting = calc.resting_energy(sex, weight_kg, height_cm, age)
    return {
        "resting_kcal": calc.round_half_up(resting),
        "activity_factor": calc.PAL[activity],
        "daily_kcal": calc.round_half_up(calc.daily_energy(resting, activity)),
        "sources": [calc.SOURCE_REE, calc.SOURCE_PAL],
    }


@app.get("/macros")
def macros(target_kcal: TargetKcal, weight_kg: Weight, goal: calc.Goal):
    """Protein, fat and carbohydrate grams for a daily energy target."""

    return calc.macro_targets(target_kcal, weight_kg, goal)


@app.get("/simulate/error")
def simulate_error():
    """Fails on purpose, to demonstrate error logs, the 5xx counter and alerts."""

    raise RuntimeError("simulated failure requested through /simulate/error")


log.info("application loaded", extra={"fields": {"version": app.version}})
