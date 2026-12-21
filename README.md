# ✈️ Travel and Trip Planner

Streamlit + SQLite app to plan trips, manage participants, track expenses,
compare budgets, and visualize spending.

## Tech Stack
Python • Streamlit • SQLite • Pandas • Altair

## Features
1. Create trip details (date + budget validation)
2. Add participants (duplicate USN check + 10-digit contact validation)
3. Record expenses (category, description, date-range check)
4. Calculate total & per-person expenses
5. Compare actual vs budget (progress bar + alerts)
6. Category-wise bar + pie charts
7. Enhancement (branch `feature/csv-export`): CSV export of expense report

## Database Schema
- **trips**: trip_id, trip_name, destination, start_date, end_date, budget_per_person
- **participants**: participant_id, trip_id, participant_name, usn, contact
- **expenses**: expense_id, trip_id, expense_category, description, amount, expense_date

## Run
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py

## AI Tools Used
ChatGPT & GitHub Copilot scaffolded the SQLite layer and Streamlit forms,
and helped debug connection handling and version compatibility.
CSV export enhancement was implemented on the `feature/csv-export` branch.

## Author
Ritesh Mandal
