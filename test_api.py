"""Run: python test_api.py  (uses a throw-away database)"""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(tempfile.mkdtemp())
from fastapi.testclient import TestClient
from api import app
c = TestClient(app); ok = []
def t(desc, method, url, code, body=None):
    r = c.request(method, url, json=body); ok.append(r.status_code == code)
    print(f"{desc}|{method} {url}|{code}|{r.status_code}|{r.text}")
trip = {"trip_name":"VTU EDUCATIONAL TOUR","destination":"Chennai","start_date":"2026-12-22","end_date":"2026-12-22","budget_per_person":200}
p = {"participant_name":"Student A","usn":"1BY25CS001","contact":"9000000001"}
e = {"expense_category":"Food","description":"momo","amount":30,"expense_date":"2026-12-22"}
t("Create trip","POST","/trips",201,trip)
t("Reject end date before start","POST","/trips",422,{**trip,"end_date":"2026-12-01"})
t("List trips","GET","/trips",200)
t("Read one trip","GET","/trips/1",200)
t("Unknown trip","GET","/trips/99",404)
t("Update trip","PUT","/trips/1",200,{**trip,"budget_per_person":250})
t("Add participant","POST","/trips/1/participants",201,p)
t("Reject duplicate USN","POST","/trips/1/participants",409,p)
t("Reject short contact","POST","/trips/1/participants",422,{**p,"usn":"X","contact":"123"})
t("List participants","GET","/trips/1/participants",200)
t("Update participant","PUT","/participants/1",200,{**p,"participant_name":"Student B"})
t("Add expense","POST","/trips/1/expenses",201,e)
t("Reject zero amount","POST","/trips/1/expenses",422,{**e,"amount":0})
t("List expenses","GET","/trips/1/expenses",200)
t("Update expense","PUT","/expenses/1",200,{**e,"amount":40})
t("Trip summary","GET","/trips/1/summary",200)
t("Delete expense","DELETE","/expenses/1",204)
t("Delete participant","DELETE","/participants/1",204)
t("Delete trip","DELETE","/trips/1",204)
print(f"TOTAL {sum(ok)}/{len(ok)}")
