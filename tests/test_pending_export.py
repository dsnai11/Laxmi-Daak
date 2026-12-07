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
