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


def test_security_logs_show_only_last_30_days(app):
    from app import db
    from app.models.security_log import SecurityLog
    from app.models.user import User
    from datetime import datetime, timedelta
    with app.app_context():
        db.session.add(SecurityLog(action='old_entry_xyz', username='old', details='old', timestamp=datetime.utcnow() - timedelta(days=60)))
        db.session.add(SecurityLog(action='new_entry_xyz', username='new', details='new', timestamp=datetime.utcnow()))
        su = User.query.filter_by(username='super_cnt').first()
        db.session.commit()
        uid = su.id
    c = app.test_client()
    with c.session_transaction() as s:
        s['_user_id'] = str(uid)
        s['_fresh'] = True
    html = c.get('/admin/security-logs').get_data(as_text=True)
    assert 'new_entry_xyz' in html or 'new' in html
    assert 'old_entry_xyz' not in html


def test_reset_link_only_sent_to_lifc_address(app, client_for, monkeypatch):
    from app import db
    from app.models.user import User
    from app.routes import auth as auth_routes
    sent = []
    monkeypatch.setattr(auth_routes, 'send_password_reset_email', lambda **kw: sent.append(kw['to_email']))
    with app.app_context():
        gm = User(name='Gmail User', username='gmailreset', email='person@gmail.com', role='employee', is_active=True)
        gm.set_password('Test-pass-1234')
        lf = User(name='Lifc User', username='lifcreset', email='person@lifc.in', role='employee', is_active=True)
        lf.set_password('Test-pass-1234')
        db.session.add_all([gm, lf])
        db.session.commit()
    c = app.test_client()
    c.post('/forgot-password', data={'username': 'gmailreset'})
    c.post('/forgot-password', data={'username': 'lifcreset'})
    assert sent == ['person@lifc.in']


def test_reset_works_when_office_email_is_typed(app, client_for, monkeypatch):
    from app import db
    from app.models.user import User
    from app.routes import auth as auth_routes
    sent = []
    monkeypatch.setattr(auth_routes, 'send_password_reset_email', lambda **kw: sent.append(kw['to_email']))
    with app.app_context():
        u = User(name='Gaurav', username='gauravreset', email='gaurav.sharma@lifc.in', role='employee', is_active=True)
        u.set_password('Test-pass-1234')
        db.session.add(u)
        db.session.commit()
    c = app.test_client()
    c.post('/forgot-password', data={'username': 'gaurav.sharma@lifc.in'})
    assert sent == ['gaurav.sharma@lifc.in']
