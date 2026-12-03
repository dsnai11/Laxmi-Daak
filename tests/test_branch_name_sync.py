"""User.branch_name/branch_code must stay in sync with branch_id.

The "Quick Select Registered Receiver" dropdown on New Dispatch shows
branch_name/branch_code as the label but selects the destination branch
by branch_id. If editing an account's branch changes branch_id without
updating branch_name/branch_code, that dropdown shows one branch while
actually filling in a different one.
"""
from app import db
from app.models.branch import Branch
from app.models.user import User


def _login_as_superadmin(app):
    with app.app_context():
        u = User.query.filter_by(username='super_test2').first()
        if not u:
            u = User(name='Super Test2', username='super_test2', role='superadmin', is_active=True)
            u.set_password('Test-pass-1234')
            db.session.add(u)
            db.session.commit()
        uid = u.id
    c = app.test_client()
    with c.session_transaction() as s:
        s['_user_id'] = str(uid)
        s['_fresh'] = True
    return c


def test_add_account_sets_branch_name_from_branch_id(app):
    client = _login_as_superadmin(app)
    with app.app_context():
        branch = Branch(branch_code='DAMOHX', name='Damoh (MP)', is_active=True)
        db.session.add(branch)
        db.session.commit()
        branch_id = branch.id

    r = client.post('/admin/accounts/add', data={
        'name': 'Damoh Contact', 'username': 'damoh_contact', 'role': 'employee',
        'branch_id': str(branch_id),
    })
    assert r.get_json()['success'] is True

    with app.app_context():
        u = User.query.filter_by(username='damoh_contact').first()
        assert u.branch_name == 'Damoh (MP)'
        assert u.branch_code == 'DAMOHX'


def test_edit_account_resyncs_branch_name_when_branch_changes(app):
    client = _login_as_superadmin(app)
    with app.app_context():
        damoh = Branch(branch_code='DAMOHY', name='Damoh (MP)', is_active=True)
        satna = Branch(branch_code='SATNAY', name='Satna', is_active=True)
        db.session.add_all([damoh, satna])
        db.session.flush()
        u = User(name='Someone', username='someone_acc', role='employee',
                  branch_id=damoh.id, branch_name=damoh.name, branch_code=damoh.branch_code,
                  is_active=True)
        u.set_password('Test-pass-1234')
        db.session.add(u)
        db.session.commit()
        user_id, satna_id = u.id, satna.id

    # Simulate the real-world drift: branch_id updated without branch_name/branch_code.
    # (This is exactly what the old code did; recreate the bad state, then fix it.)
    r = client.post(f'/admin/accounts/edit/{user_id}', data={'branch_id': str(satna_id)})
    assert r.get_json()['success'] is True

    with app.app_context():
        u = db.session.get(User, user_id)
        assert u.branch_id == satna_id
        assert u.branch_name == 'Satna'
        assert u.branch_code == 'SATNAY'
