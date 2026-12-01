"""Excel download on the Overdue Parcels page exports exactly what that page lists."""
from datetime import date, timedelta

import openpyxl
from io import BytesIO


def test_overdue_export_button_present_and_downloads_only_overdue(client_for, make_parcel):
    past = date.today() - timedelta(days=3)
    future = date.today() + timedelta(days=3)

    overdue_tn, _ = make_parcel(status='pending', due_date=past)
    make_parcel(status='delivered', due_date=past)   # finished: not overdue
    make_parcel(status='pending', due_date=future)   # not due yet

    client = client_for('manager_a')

    page = client.get('/dispatch/overdue')
    assert page.status_code == 200
    assert b'Download Excel' in page.data

    r = client.get('/dispatch/overdue/export')
    assert r.status_code == 200
    assert r.mimetype == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

    wb = openpyxl.load_workbook(BytesIO(r.data))
    ws = wb.active
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    tracking_numbers = [row[0] for row in rows]

    assert tracking_numbers == [overdue_tn]


def test_overdue_export_requires_login(app):
    r = app.test_client().get('/dispatch/overdue/export')
    assert r.status_code in (302, 401)
