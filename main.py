import os
import re
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from supabase import Client, create_client
from dotenv import load_dotenv
load_dotenv()

url: str = os.environ.get("SUPABASE_URL")
key: str = os.environ.get("SUPABASE_KEY")
supabase: Client = create_client(url, key)

app = FastAPI()

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"status": "error", "message": "Invalid parameter type"}
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"status": "error", "message": "Server failure"}
    )

app.add_middleware(
    CORSMiddleware,
    allow_headers=["*"],
    allow_origins=["*"],
    allow_methods=["*"]
)

# Constants — defined once, not rebuilt on every request
VALID_GENDERS = ["male", "female"]
VALID_AGE_GROUPS = ["child", "teenager", "adult", "senior"]
VALID_SORT_BY = ["age", "created_at", "gender_probability"]
VALID_ORDER = ["asc", "desc"]

COUNTRY_MAP = {
    "nigeria": "NG",
    "ghana": "GH",
    "kenya": "KE",
    "tanzania": "TZ",
    "uganda": "UG",
    "ethiopia": "ET",
    "south africa": "ZA",
    "cameroon": "CM",
    "senegal": "SN",
    "ivory coast": "CI",
    "cote d'ivoire": "CI",
    "mali": "ML",
    "burkina faso": "BF",
    "niger": "NE",
    "chad": "TD",
    "angola": "AO",
    "mozambique": "MZ",
    "zambia": "ZM",
    "zimbabwe": "ZW",
    "rwanda": "RW",
    "somalia": "SO",
    "sudan": "SD",
    "egypt": "EG",
    "morocco": "MA",
    "algeria": "DZ",
    "tunisia": "TN",
    "libya": "LY",
    "madagascar": "MG",
    "malawi": "MW",
    "botswana": "BW",
    "namibia": "NA",
    "benin": "BJ",
    "togo": "TG",
    "sierra leone": "SL",
    "liberia": "LR",
    "guinea": "GN",
    "congo": "CG",
    "democratic republic of congo": "CD",
    "drc": "CD",
    "eritrea": "ER",
    "djibouti": "DJ",
    "gambia": "GM",
    "guinea-bissau": "GW",
    "equatorial guinea": "GQ",
    "gabon": "GA",
    "cape verde": "CV",
    "mauritius": "MU",
    "seychelles": "SC",
    "comoros": "KM",
    "lesotho": "LS",
    "swaziland": "SZ",
    "eswatini": "SZ",
    "burundi": "BI",
    "central african republic": "CF",
    "south sudan": "SS",
}


# Shared query builder — used by both endpoints
def build_query(filters: dict, sort_by, order, page, limit):
    query = supabase.table("tasktwoprofiles").select("*", count="exact")

    if filters.get("gender") is not None:
        query = query.eq("gender", filters["gender"])
    if filters.get("age_group") is not None:
        query = query.eq("age_group", filters["age_group"])
    if filters.get("country_id") is not None:
        query = query.eq("country_id", filters["country_id"])
    if filters.get("min_age") is not None:
        query = query.gte("age", filters["min_age"])
    if filters.get("max_age") is not None:
        query = query.lte("age", filters["max_age"])
    if filters.get("min_gender_probability") is not None:
        query = query.gte("gender_probability", filters["min_gender_probability"])
    if filters.get("min_country_probability") is not None:
        query = query.gte("country_probability", filters["min_country_probability"])

    if sort_by and sort_by in VALID_SORT_BY and order and order in VALID_ORDER:
        query = query.order(sort_by, desc=(order == "desc"))

    start = (page - 1) * limit
    end = start + limit - 1
    query = query.range(start, end)

    return query.execute()


@app.get("/")
async def root():
    return {"message": "Root point is okay"}

@app.get("/api/profiles/search")
async def search(
    q: str,
    sort_by: str | None = None,
    order: str | None = None,
    page: int = 1,
    limit: int = 10
):
    search_filters = {}
    q_lower = q.lower()

    # Multi-word phrases first
    if "middle aged" in q_lower:
        search_filters["age_group"] = "adult"

    # Country check
    for country, code in COUNTRY_MAP.items():
        if country in q_lower:
            search_filters["country_id"] = code
            break

    # "above X" and "below X" number extraction
    above_match = re.search(r"(?:above|over) (\d+)", q_lower)
    if above_match:
        search_filters["min_age"] = int(above_match.group(1))

    below_match = re.search(r"(?:below|under) (\d+)", q_lower)
    if below_match:
        search_filters["max_age"] = int(below_match.group(1))

    # Word by word
    for word in q_lower.split():
        word = word.rstrip("s")
        if word == "young":
            search_filters["min_age"] = 16
            search_filters["max_age"] = 24
        if word in ["male", "female"]:
            search_filters["gender"] = word
        if word in VALID_AGE_GROUPS:
            search_filters["age_group"] = word

    # If nothing was parsed, query is uninterpretable
    if not search_filters:
        raise HTTPException(status_code=400, detail={"status": "error", "message": "Unable to interpret query"})

    if limit > 50:
        limit = 50

    print("search_filters:", search_filters)
    try:
        response = build_query(search_filters, sort_by, order, page, limit)
    except Exception as e:
        raise HTTPException(status_code=502, detail={"status": "error", "message": "Server failure"})

    return {
        "status": "success",
        "page": page,
        "limit": limit,
        "total": response.count,
        "data": response.data
    }


@app.get("/api/profiles")
async def get_users(
    gender: str | None = None,
    age_group: str | None = None,
    country_id: str | None = None,
    min_age: int | None = None,
    max_age: int | None = None,
    min_gender_probability: float | None = None,
    min_country_probability: float | None = None,
    sort_by: str | None = None,
    order: str | None = None,
    page: int = 1,
    limit: int = 10
):
    if gender and gender not in VALID_GENDERS:
        raise HTTPException(status_code=400, detail={"status": "error", "message": "Invalid query parameters"})
    if age_group and age_group not in VALID_AGE_GROUPS:
        raise HTTPException(status_code=400, detail={"status": "error", "message": "Invalid query parameters"})
    if sort_by and sort_by not in VALID_SORT_BY:
        raise HTTPException(status_code=400, detail={"status": "error", "message": "Invalid query parameters"})
    if order and order not in VALID_ORDER:
        raise HTTPException(status_code=400, detail={"status": "error", "message": "Invalid query parameters"})

    if limit > 50:
        limit = 50

    filters = {
        "gender": gender,
        "age_group": age_group,
        "country_id": country_id,
        "min_age": min_age,
        "max_age": max_age,
        "min_gender_probability": min_gender_probability,
        "min_country_probability": min_country_probability,
    }

    try:
        response = build_query(filters, sort_by, order, page, limit)
    except Exception as e:
        raise HTTPException(status_code=502, detail={"status": "error", "message": "Server failure"})

    return {
        "status": "success",
        "page": page,
        "limit": limit,
        "total": response.count,
        "data": response.data
    }


