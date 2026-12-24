"""REST API for the Travel and Trip Planner (same trips.db as the Streamlit app).
Run with:  uvicorn api:app --reload      Interactive docs: http://127.0.0.1:8000/docs
"""
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app import CATEGORIES, get_conn, init_db

init_db()
app = FastAPI(title="Travel and Trip Planner API", version="1.0")


class Base(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class Trip(Base):
    trip_name: str = Field(min_length=1)
    destination: str = Field(min_length=1)
    start_date: date
    end_date: date
    budget_per_person: float = Field(gt=0)

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be before the start date.")
        return self


class Participant(Base):
    participant_name: str = Field(min_length=1)
    usn: str = Field(min_length=1)
    contact: str = Field(pattern=r"^\d{10}$")


class Expense(Base):
    expense_category: Literal[tuple(CATEGORIES)]
    description: str = ""
    amount: float = Field(gt=0)
    expense_date: date


def query(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.execute(sql, params)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def write(sql, params=()):
    conn = get_conn()
    try:
        with conn:
            return conn.execute(sql, params).lastrowid
    finally:
        conn.close()


def find(table, id_column, value):
    rows = query(f"SELECT * FROM {table} WHERE {id_column} = ?", (value,))
    if not rows:
        raise HTTPException(404, f"{id_column} {value} not found")
    return rows[0]


def values(model):
    return [v.isoformat() if isinstance(v, date) else v for v in model.model_dump().values()]


def insert(table, data):
    marks = ", ".join("?" * len(data))
    return write(f"INSERT INTO {table} ({', '.join(data)}) VALUES ({marks})", list(data.values()))


def update(table, id_column, row_id, model):
    sets = ", ".join(f"{name} = ?" for name in type(model).model_fields)
    write(f"UPDATE {table} SET {sets} WHERE {id_column} = ?", values(model) + [row_id])
    return find(table, id_column, row_id)


def fields(model):
    return dict(zip(type(model).model_fields, values(model)))


def check_usn(trip_id, usn, ignore_id=0):
    if query("SELECT 1 FROM participants WHERE trip_id = ? AND UPPER(usn) = ? "
             "AND participant_id != ?", (trip_id, usn.upper(), ignore_id)):
        raise HTTPException(409, "This USN is already added to the trip.")


# ---------------------------------------------------------------- TRIPS
@app.get("/trips")
def list_trips():
    return query("SELECT * FROM trips ORDER BY trip_id")


@app.post("/trips", status_code=201)
def create_trip(trip: Trip):
    return find("trips", "trip_id", insert("trips", fields(trip)))


@app.get("/trips/{trip_id}")
def get_one_trip(trip_id: int):
    return find("trips", "trip_id", trip_id)


@app.put("/trips/{trip_id}")
def update_trip(trip_id: int, trip: Trip):
    find("trips", "trip_id", trip_id)
    return update("trips", "trip_id", trip_id, trip)


@app.delete("/trips/{trip_id}", status_code=204)
def delete_trip(trip_id: int):
    find("trips", "trip_id", trip_id)
    conn = get_conn()
    try:
        with conn:
            for table in ("expenses", "participants", "trips"):
                conn.execute(f"DELETE FROM {table} WHERE trip_id = ?", (trip_id,))
    finally:
        conn.close()
    return Response(status_code=204)


# ---------------------------------------------------------------- PARTICIPANTS
@app.get("/trips/{trip_id}/participants")
def list_participants(trip_id: int):
    find("trips", "trip_id", trip_id)
    return query("SELECT * FROM participants WHERE trip_id = ?", (trip_id,))


@app.post("/trips/{trip_id}/participants", status_code=201)
def add_participant(trip_id: int, person: Participant):
    find("trips", "trip_id", trip_id)
    check_usn(trip_id, person.usn)
    person.usn = person.usn.upper()
    new_id = insert("participants", {"trip_id": trip_id, **fields(person)})
    return find("participants", "participant_id", new_id)


@app.put("/participants/{participant_id}")
def update_participant(participant_id: int, person: Participant):
    old = find("participants", "participant_id", participant_id)
    check_usn(old["trip_id"], person.usn, participant_id)
    person.usn = person.usn.upper()
    return update("participants", "participant_id", participant_id, person)


@app.delete("/participants/{participant_id}", status_code=204)
def delete_participant(participant_id: int):
    find("participants", "participant_id", participant_id)
    write("DELETE FROM participants WHERE participant_id = ?", (participant_id,))
    return Response(status_code=204)


# ---------------------------------------------------------------- EXPENSES
@app.get("/trips/{trip_id}/expenses")
def list_expenses(trip_id: int):
    find("trips", "trip_id", trip_id)
    return query("SELECT * FROM expenses WHERE trip_id = ?", (trip_id,))


@app.post("/trips/{trip_id}/expenses", status_code=201)
def add_expense(trip_id: int, expense: Expense):
    find("trips", "trip_id", trip_id)
    new_id = insert("expenses", {"trip_id": trip_id, **fields(expense)})
    return find("expenses", "expense_id", new_id)


@app.put("/expenses/{expense_id}")
def update_expense(expense_id: int, expense: Expense):
    find("expenses", "expense_id", expense_id)
    return update("expenses", "expense_id", expense_id, expense)


@app.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int):
    find("expenses", "expense_id", expense_id)
    write("DELETE FROM expenses WHERE expense_id = ?", (expense_id,))
    return Response(status_code=204)


# ---------------------------------------------------------------- SUMMARY
@app.get("/trips/{trip_id}/summary")
def summary(trip_id: int):
    trip = find("trips", "trip_id", trip_id)
    rows = query("SELECT expense_category AS c, SUM(amount) AS t FROM expenses "
                 "WHERE trip_id = ? GROUP BY expense_category", (trip_id,))
    n = query("SELECT COUNT(*) AS n FROM participants WHERE trip_id = ?", (trip_id,))[0]["n"]
    total = sum(r["t"] for r in rows)
    budget = trip["budget_per_person"] * n
    return {
        "total_expense": total,
        "participants": n,
        "expense_per_person": round(total / n, 2) if n else 0,
        "total_budget": budget,
        "remaining": budget - total,
        "over_budget": bool(n) and total > budget,
        "by_category": {r["c"]: r["t"] for r in rows},
    }
