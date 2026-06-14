import json, random, string
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sys
sys.path.insert(0, str(Path(__file__).parent))
from db.database import init_db, cleanup_expired, save_booking, get_booking
from pdf_generator import generate_pdf

app = FastAPI(title="corte.", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
BASE_DIR = Path(__file__).parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

@app.on_event("startup")
def startup(): init_db()

@app.middleware("http")
async def cleanup_middleware(request: Request, call_next):
    cleanup_expired()
    return await call_next(request)

class FlightSegment(BaseModel):
    dep_code: str; dep_city: str; arr_code: str; arr_city: str
    flight_no: str; aircraft: str
    dep_date: str; dep_time: str; arr_date: str; arr_time: str

class BookingRequest(BaseModel):
    first_name: str; last_name: str; passport: str
    flights: list[FlightSegment]
    return_flights: list[FlightSegment] = []
    price: str = "0.00"
    currency: str = "EUR"

def gen_code():
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))

def unique_code():
    for _ in range(10):
        c = gen_code()
        if not get_booking(c): return c
    raise RuntimeError("no unique code")

@app.post("/api/create_booking")
async def create_booking(data: BookingRequest):
    if not data.flights:
        raise HTTPException(400, "At least one flight segment required")
    code = unique_code()
    all_flights = [f.dict() for f in data.flights]
    ret_flights  = [f.dict() for f in data.return_flights]
    flights_blob = json.dumps({"outbound": all_flights, "return": ret_flights,
                                "price": data.price, "currency": data.currency})
    save_booking(code, data.first_name, data.last_name, data.passport, flights_blob)
    pdf_bytes = generate_pdf(
        reservation_code=code, first_name=data.first_name,
        last_name=data.last_name, passport=data.passport,
        flights=all_flights, return_flights=ret_flights or None,
        price=data.price, currency=data.currency,
    )
    return Response(content=pdf_bytes, media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="corte_{code}.pdf"',
                 "X-Reservation-Code": code})

@app.get("/api/verify/{code}")
async def verify_booking(code: str):
    row = get_booking(code.upper())
    if not row: raise HTTPException(404, "Booking not found or expired")
    b = json.loads(row["flights_data"])
    return JSONResponse({"reservation_code": row["reservation_code"],
        "first_name": row["first_name"], "last_name": row["last_name"],
        "passport": row["passport"], "created_at": row["created_at"],
        "outbound": b.get("outbound", []), "return_flights": b.get("return", []),
        "price": b.get("price", ""), "currency": b.get("currency", "EUR")})

@app.get("/{full_path:path}")
async def spa(full_path: str):
    return FileResponse(BASE_DIR / "templates" / "index.html")

@app.get("/")
async def root():
    return FileResponse(BASE_DIR / "templates" / "index.html")