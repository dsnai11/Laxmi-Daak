"""Two branches/accounts must never share one contact e-mail (Accounts & Logins -> Contact)."""
import os
import tempfile

import openpyxl

from app import db
from app.models.branch import Branch
from app.models.user import User
from app.services.import_service import import_branches_from_excel


def _login_as_superadmin(app):
    """Create a throw-away superadmin and return a logged-in test client for it."""
    with app.app_context():
        u = User.query.filter_by(username='super_test').first()
        if not u:
            u = User(name='Super Test', username='super_test', role='superadmin', is_active=True)
            u.set_password('Test-pass-1234')
            db.session.add(u)
            db.session.commit()
        uid = u.id
    c = app.test_client()
    with c.session_transaction() as s:
        s['_user_id'] = str(uid)
        s['_fresh'] = True
    return c


def _workbook(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(['branch_code', 'name', 'city', 'state', 'address', 'phone', 'pincode', 'email'])
    for r in rows:
        ws.append(r)
    path = os.path.join(tempfile.gettempdir(), '_dup_email_import_test.xlsx')
    wb.save(path)
    return path


def test_bulk_import_leaves_the_second_branchs_email_blank(app):
    path = _workbook([
        ['DUPA', 'Dup Branch A', 'City', 'Rajasthan', '', '', '111111', 'shared@lifc.in'],
        ['DUPB', 'Dup Branch B', 'City', 'Rajasthan', '', '', '222222', 'shared@lifc.in'],
    ])
    with app.app_context():
        results = import_branches_from_excel(path)
        assert results['failed'] == 0
        assert results['success'] == 2
        assert any('already used' in e for e in results['errors'])

        branch_a = Branch.query.filter_by(branch_code='DUPA').first()
        branch_b = Branch.query.filter_by(branch_code='DUPB').first()
        user_a = User.query.filter_by(username='Dupbrancha').first()
        user_b = User.query.filter_by(username='Dupbranchb').first()

        assert branch_a.email == 'shared@lifc.in'
        assert branch_b.email == ''
        assert user_a.email == 'shared@lifc.in'
        assert user_b.email == ''


def test_add_account_rejects_an_email_already_in_use(app):
    client = _login_as_superadmin(app)
    with app.app_context():
        existing = User(name='Existing', username='existing_acc', role='employee',
                         email='taken@lifc.in', is_active=True)
        existing.set_password('Test-pass-1234')
        db.session.add(existing)
        db.session.commit()

    r = client.post('/admin/accounts/add', data={
        'name': 'New Guy', 'username': 'new_guy_acc', 'email': 'taken@lifc.in',
    })
    assert r.status_code == 400
    assert r.get_json()['success'] is False
    assert 'already used' in r.get_json()['message']

    with app.app_context():
        assert User.query.filter_by(username='new_guy_acc').first() is None


def test_add_branch_rejects_an_email_already_in_use(app):
    client = _login_as_superadmin(app)
    with app.app_context():
        db.session.add(Branch(branch_code='BR1', name='Branch One', email='branch1@lifc.in', is_active=True))
        db.session.commit()

    r = client.post('/admin/branches/add', data={
        'branch_code': 'BR2', 'name': 'Branch Two', 'email': 'branch1@lifc.in',
    })
    assert r.status_code == 400
    assert r.get_json()['success'] is False
    assert 'already used' in r.get_json()['message']

    with app.app_context():
        assert Branch.query.filter_by(branch_code='BR2').first() is None
