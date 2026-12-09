"""Superadmin can download every branch's data as Excel."""
import io

import openpyxl


def test_branch_export_lists_all_branches_with_state(app, client_for):
    from app import db
    from app.models.branch import Branch
    import uuid
    code = 'EXP' + uuid.uuid4().hex[:6].upper()
    with app.app_context():
        db.session.add(Branch(branch_code=code, name='Amreli (GUJARAT)', state='Rajasthan', is_active=True))
        db.session.commit()

    from app.models.user import User
    with app.app_context():
        su = User.query.filter_by(username='super_test_exp').first()
        if not su:
            su = User(name='Super Exp', username='super_test_exp', role='superadmin', is_active=True)
            su.set_password('Test-pass-1234')
            db.session.add(su)
            db.session.commit()
        uid = su.id
    c = app.test_client()
    with c.session_transaction() as s:
        s['_user_id'] = str(uid)
        s['_fresh'] = True

    r = c.get('/admin/branches/export')
    assert r.status_code == 200
    ws = openpyxl.load_workbook(io.BytesIO(r.data)).active
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    mine = [row for row in rows if row[0] == code]
    assert mine and mine[0][3] == 'Gujarat'  # state taken from the name, not the wrong field
    assert [c.value for c in ws[1]][:4] == ['Branch Code', 'Name', 'City', 'State']


def test_branch_export_requires_superadmin(app, client_for):
    assert client_for('manager_a').get('/admin/branches/export').status_code == 403



def test_accounts_page_shows_active_branch_count(app):
    from app import db
    from app.models.branch import Branch
    from app.models.user import User
    import uuid
    with app.app_context():
        db.session.add(Branch(branch_code='INA' + uuid.uuid4().hex[:6].upper(), name='Inactive Test', is_active=False))
        su = User.query.filter_by(username='super_cnt').first()
        if not su:
            su = User(name='Super Cnt', username='super_cnt', role='superadmin', is_active=True)
            su.set_password('Test-pass-1234')
            db.session.add(su)
        db.session.commit()
        uid = su.id
    c = app.test_client()
    with c.session_transaction() as s:
        s['_user_id'] = str(uid)
        s['_fresh'] = True
    html = c.get('/admin/accounts').get_data(as_text=True)
    assert 'Active Branches' in html
    assert 'inactive' in html
