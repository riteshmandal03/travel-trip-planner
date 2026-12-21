# Enhancement: CSV Export of Expense Report

## Branch
feature/csv-export

## What it does
Adds a "Download expense report (CSV)" button on the Summary and Budget page.
Clicking it downloads a CSV file containing all expenses for the selected trip,
joined with the trip name.

## Where in code
`app.py` -> `page_summary()` -> the "Download report" section.

## Why
Teachers and trip organizers need a portable expense report to submit or share.
A CSV file opens directly in Excel or Google Sheets without extra software.

## How it was tested
1. Created a trip, added participants, and recorded 4 expenses.
2. Opened Summary and Budget.
3. Clicked "Download expense report (CSV)".
4. Verified the CSV contains expense_id, expense_category, description, amount,
   expense_date, and trip_name.
