"""Travel and Trip Planner - Streamlit + SQLite
Run with:  streamlit run app.py
"""
import re
import sqlite3
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

DB_NAME = "trips.db"
CATEGORIES = [
    "Transport",
    "Accommodation",
    "Food",
    "Tickets/Entry",
    "Shopping",
    "Miscellaneous",
]


# ---------------------------------------------------------------- DATABASE
def get_conn():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create trips.db and the three tables if they do not exist."""
    conn = get_conn()
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS trips (
                    trip_id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    trip_name         TEXT NOT NULL,
                    destination       TEXT NOT NULL,
                    start_date        TEXT NOT NULL,
                    end_date          TEXT NOT NULL,
                    budget_per_person REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS participants (
                    participant_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                    trip_id          INTEGER NOT NULL,
                    participant_name TEXT NOT NULL,
                    usn              TEXT NOT NULL,
                    contact          TEXT NOT NULL,
                    FOREIGN KEY (trip_id) REFERENCES trips(trip_id)
                );

                CREATE TABLE IF NOT EXISTS expenses (
                    expense_id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    trip_id          INTEGER NOT NULL,
                    expense_category TEXT NOT NULL,
                    description      TEXT,
                    amount           REAL NOT NULL,
                    expense_date     TEXT NOT NULL,
                    FOREIGN KEY (trip_id) REFERENCES trips(trip_id)
                );
                """
            )
    finally:
        conn.close()


def run_query(sql, params=()):
    """Run a SELECT and return a DataFrame. Always closes the connection."""
    conn = get_conn()
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


def execute(sql, params=()):
    """Run an INSERT/UPDATE/DELETE. Always closes the connection."""
    conn = get_conn()
    try:
        with conn:
            conn.execute(sql, params)
    finally:
        conn.close()


def delete_row(table, id_column, id_value):
    execute(f"DELETE FROM {table} WHERE {id_column} = ?", (int(id_value),))


def delete_trip_cascade(trip_id):
    """Delete a trip and all its related participants and expenses."""
    conn = get_conn()
    try:
        with conn:
            conn.execute("DELETE FROM expenses WHERE trip_id = ?", (int(trip_id),))
            conn.execute("DELETE FROM participants WHERE trip_id = ?", (int(trip_id),))
            conn.execute("DELETE FROM trips WHERE trip_id = ?", (int(trip_id),))
    finally:
        conn.close()


def trip_selector(label, key):
    """Dropdown of trips. Returns trip_id (int) or None if no trips exist."""
    trips = run_query("SELECT trip_id, trip_name, destination FROM trips ORDER BY trip_id")
    if trips.empty:
        st.info("No trips yet. Please create a trip first.")
        return None
    options = {
        int(r.trip_id): f"{r.trip_name} - {r.destination}" for r in trips.itertuples()
    }
    return st.selectbox(label, list(options.keys()), format_func=lambda x: options[x], key=key)


def get_trip(trip_id):
    return run_query("SELECT * FROM trips WHERE trip_id = ?", (int(trip_id),)).iloc[0]


# ------------------------------------------------------------------ PAGES
def page_create_trip():
    st.header("Create Trip")
    with st.form("trip_form", clear_on_submit=True):
        name = st.text_input("Trip name")
        destination = st.text_input("Destination")
        c1, c2 = st.columns(2)
        start = c1.date_input("Start date", value=date.today())
        end = c2.date_input("End date", value=date.today())
        budget = st.number_input("Budget per person (INR)", min_value=0.0, step=100.0)
        submitted = st.form_submit_button("Save trip")

    if submitted:
        if not name.strip() or not destination.strip():
            st.error("Trip name and destination are required.")
        elif end < start:
            st.error("End date cannot be before the start date.")
        elif budget <= 0:
            st.error("Budget per person must be greater than 0.")
        else:
            execute(
                "INSERT INTO trips (trip_name, destination, start_date, end_date, budget_per_person) "
                "VALUES (?, ?, ?, ?, ?)",
                (name.strip(), destination.strip(), start.isoformat(), end.isoformat(), budget),
            )
            st.success(f"Trip '{name}' created.")

    st.subheader("All trips")
    trips_df = run_query("SELECT * FROM trips ORDER BY trip_id DESC")
    st.dataframe(trips_df, use_container_width=True)

    # ---- Delete Trip ----
    if not trips_df.empty:
        st.subheader("Delete a Trip")
        del_opts = {
            int(r.trip_id): f"#{r.trip_id} - {r.trip_name} ({r.destination})"
            for r in trips_df.itertuples()
        }
        del_id = st.selectbox(
            "Select trip to delete (this also deletes its participants and expenses)",
            list(del_opts.keys()),
            format_func=lambda x: del_opts[x],
            key="del_trip_sel",
        )
        if st.button("🗑️ Delete trip and all its data", type="primary"):
            delete_trip_cascade(del_id)
            st.success("Trip and all related data deleted.")
            st.rerun()


def page_add_participants():
    st.header("Add Participants")
    trip_id = trip_selector("Select trip", "part_trip")
    if trip_id is None:
        return

    with st.form("part_form", clear_on_submit=True):
        name = st.text_input("Participant name")
        usn = st.text_input("USN")
        contact = st.text_input("Contact number (10 digits)")
        submitted = st.form_submit_button("Add participant")

    if submitted:
        dup = run_query(
            "SELECT 1 FROM participants WHERE trip_id = ? AND UPPER(usn) = ?",
            (int(trip_id), usn.strip().upper()),
        )
        if not name.strip() or not usn.strip():
            st.error("Name and USN are required.")
        elif not re.fullmatch(r"\d{10}", contact.strip()):
            st.error("Contact must be exactly 10 digits.")
        elif not dup.empty:
            st.error("This USN is already added to the trip.")
        else:
            execute(
                "INSERT INTO participants (trip_id, participant_name, usn, contact) VALUES (?, ?, ?, ?)",
                (int(trip_id), name.strip(), usn.strip().upper(), contact.strip()),
            )
            st.success(f"{name} added.")

    st.subheader("Participants on this trip")
    parts_df = run_query(
        "SELECT * FROM participants WHERE trip_id = ? ORDER BY participant_id",
        (int(trip_id),),
    )
    st.dataframe(parts_df, use_container_width=True)

    # ---- Delete Participant ----
    if not parts_df.empty:
        del_p_opts = {
            int(r.participant_id): f"{r.participant_name} ({r.usn})"
            for r in parts_df.itertuples()
        }
        p_id = st.selectbox(
            "Select participant to remove",
            list(del_p_opts.keys()),
            format_func=lambda x: del_p_opts[x],
            key="del_part_sel",
        )
        if st.button("🗑️ Remove participant"):
            delete_row("participants", "participant_id", p_id)
            st.success("Participant removed.")
            st.rerun()


def page_record_expenses():
    st.header("Record Expenses")
    trip_id = trip_selector("Select trip", "exp_trip")
    if trip_id is None:
        return

    with st.form("exp_form", clear_on_submit=True):
        category = st.selectbox("Category", CATEGORIES)
        description = st.text_input("Description")
        c1, c2 = st.columns(2)
        amount = c1.number_input("Amount (INR)", min_value=0.0, step=50.0)
        exp_date = c2.date_input("Expense date", value=date.today())
        submitted = st.form_submit_button("Add expense")

    if submitted:
        trip = get_trip(trip_id)
        if amount <= 0:
            st.error("Amount must be greater than 0.")
        elif not (trip.start_date <= exp_date.isoformat() <= trip.end_date):
            st.warning(
                f"Expense date is outside the trip dates ({trip.start_date} to {trip.end_date}). "
                "Saved anyway."
            )
            execute(
                "INSERT INTO expenses (trip_id, expense_category, description, amount, expense_date) "
                "VALUES (?, ?, ?, ?, ?)",
                (int(trip_id), category, description.strip(), amount, exp_date.isoformat()),
            )
        else:
            execute(
                "INSERT INTO expenses (trip_id, expense_category, description, amount, expense_date) "
                "VALUES (?, ?, ?, ?, ?)",
                (int(trip_id), category, description.strip(), amount, exp_date.isoformat()),
            )
            st.success("Expense recorded.")

    st.subheader("Expenses for this trip")
    exp_df = run_query(
        "SELECT * FROM expenses WHERE trip_id = ? ORDER BY expense_date DESC",
        (int(trip_id),),
    )
    st.dataframe(exp_df, use_container_width=True)

    # ---- Delete Expense ----
    if not exp_df.empty:
        del_e_opts = {
            int(r.expense_id): f"#{r.expense_id} - {r.expense_category} (Rs {r.amount})"
            for r in exp_df.itertuples()
        }
        e_id = st.selectbox(
            "Select expense to delete",
            list(del_e_opts.keys()),
            format_func=lambda x: del_e_opts[x],
            key="del_exp_sel",
        )
        if st.button("🗑️ Delete expense"):
            delete_row("expenses", "expense_id", e_id)
            st.success("Expense deleted.")
            st.rerun()


def page_summary():
    st.header("Expense Summary and Budget Comparison")
    trip_id = trip_selector("Select trip", "sum_trip")
    if trip_id is None:
        return

    trip = get_trip(trip_id)
    total = float(
        run_query(
            "SELECT COALESCE(SUM(amount), 0) AS t FROM expenses WHERE trip_id = ?",
            (int(trip_id),),
        ).t[0]
    )
    n = int(
        run_query(
            "SELECT COUNT(*) AS n FROM participants WHERE trip_id = ?",
            (int(trip_id),),
        ).n[0]
    )

    per_person = total / n if n else 0.0
    total_budget = trip.budget_per_person * n
    diff = total_budget - total

    c1, c2, c3 = st.columns(3)
    c1.metric("Total expenses", f"Rs {total:,.2f}")
    c2.metric("Participants", n)
    c3.metric("Expense per person", f"Rs {per_person:,.2f}")

    if n == 0:
        st.warning("Add participants to calculate per-person cost and the total budget.")
        return

    st.subheader("Actual vs Budget")
    c4, c5, c6 = st.columns(3)
    c4.metric("Budget per person", f"Rs {trip.budget_per_person:,.2f}")
    c5.metric("Total budget", f"Rs {total_budget:,.2f}")
    c6.metric(
        "Remaining" if diff >= 0 else "Over budget",
        f"Rs {abs(diff):,.2f}",
        delta=f"{diff:,.2f}",
    )

    used = total / total_budget if total_budget else 0
    st.progress(min(used, 1.0), text=f"{used * 100:.1f}% of budget used")
    if diff >= 0:
        st.success("Within budget.")
    else:
        st.error("Over budget! Actual expenses exceed the planned budget.")

    compare = pd.DataFrame(
        {"Type": ["Budget", "Actual"], "Amount": [total_budget, total]}
    ).set_index("Type")
    st.bar_chart(compare)

    # ---- Enhancement: downloadable expense report (feature branch) ----
    st.subheader("Download report")
    report = run_query(
        "SELECT e.expense_id, e.expense_category, e.description, e.amount, e.expense_date, "
        "t.trip_name FROM expenses e JOIN trips t ON e.trip_id = t.trip_id "
        "WHERE e.trip_id = ? ORDER BY e.expense_date",
        (int(trip_id),),
    )
    if report.empty:
        st.info("No expenses to export yet.")
    else:
        st.download_button(
            "⬇️ Download expense report (CSV)",
            report.to_csv(index=False).encode("utf-8"),
            file_name=f"trip_{trip_id}_expenses.csv",
            mime="text/csv",
        )


def page_charts():
    st.header("Category-wise Expense Charts")
    trip_id = trip_selector("Select trip", "chart_trip")
    if trip_id is None:
        return

    df = run_query(
        "SELECT expense_category AS Category, SUM(amount) AS Total "
        "FROM expenses WHERE trip_id = ? GROUP BY expense_category ORDER BY Total DESC",
        (int(trip_id),),
    )
    if df.empty:
        st.info("No expenses recorded for this trip yet.")
        return

    df["Percent"] = (df["Total"] / df["Total"].sum() * 100).round(1)

    left, right = st.columns(2)
    with left:
        st.subheader("Bar chart")
        st.bar_chart(df.set_index("Category")["Total"])
    with right:
        st.subheader("Pie chart")
        pie = (
            alt.Chart(df)
            .mark_arc()
            .encode(
                theta="Total:Q",
                color="Category:N",
                tooltip=["Category", "Total", "Percent"],
            )
        )
        st.altair_chart(pie, use_container_width=True)

    st.dataframe(df, use_container_width=True)


# ------------------------------------------------------------------- MAIN
def main():
    st.set_page_config(
        page_title="Travel and Trip Planner", page_icon="🧳", layout="wide"
    )
    init_db()

    st.title("🧳 Travel and Trip Planner")
    pages = {
        "Create Trip": page_create_trip,
        "Add Participants": page_add_participants,
        "Record Expenses": page_record_expenses,
        "Summary and Budget": page_summary,
        "Expense Charts": page_charts,
    }
    choice = st.sidebar.radio("Navigation", list(pages.keys()))
    pages[choice]()


if __name__ == "__main__":
    main()