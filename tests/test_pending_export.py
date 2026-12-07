"""Pending parcels can be downloaded as Excel, and only pending/in-transit ones are included."""
import io

import openpyxl


def test_pending_export_lists_only_pending_and_in_transit(client_for, make_parcel):
    pending_tn, _ = make_parcel(status='pending')
    transit_tn, _ = make_parcel(status='in_transit')
    delivered_tn, _ = make_parcel(status='delivered', is_archived=True)

    client = client_for('manager_a')
    page = client.get('/dispatch/list')
    assert page.status_code == 200
    assert b'Download Pending Excel' in page.data

    r = client.get('/dispatch/pending/export')
    assert r.status_code == 200
    assert r.mimetype == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

    ws = openpyxl.load_workbook(io.BytesIO(r.data)).active
    tracking = [row[0] for row in ws.iter_rows(min_row=2, values_only=True)]
    assert pending_tn in tracking and transit_tn in tracking
    assert delivered_tn not in tracking


def test_pending_export_has_state_column(client_for, make_parcel):
    make_parcel(status='pending')
    r = client_for('manager_a').get('/dispatch/pending/export')
    ws = openpyxl.load_workbook(io.BytesIO(r.data)).active
    header = [c.value for c in ws[1]]
    assert header[-1] == 'State'
    state = ws.cell(row=2, column=len(header)).value
    assert state == 'Rajasthan'  # seeded branch B is in Rajasthan
