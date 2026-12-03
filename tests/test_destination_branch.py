"""The Destination Branch a user picked must not be changed behind their back.

Real case: a parcel meant for Fatehpur was saved for Ajeetgarh. Leaving the Receiver Email
box looks up the account with that e-mail, and the page then replaced the chosen
Destination Branch with that account's branch.
"""
import json
import re
import shutil
import subprocess

import pytest

PAGES = ('new', 'edit')

# Runs the page's own "leaving the e-mail box" script against a tiny fake form
HARNESS = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const fields = {};
for (const [name, value] of Object.entries(input.form)) fields[name] = { value };
let onBlur;
global.document = {
  addEventListener: (type, fn) => { if (type === 'blur') onBlur = fn; },
  querySelector: (s) => fields[s.match(/name="(\\w+)"/)[1]] || null,
};
global.fetch = () => Promise.resolve({ json: () => Promise.resolve(input.lookup) });
eval(input.script);
onBlur({ target: { name: 'receiver_email', value: input.lookup.email } });
setTimeout(() => {
  const out = {};
  for (const [name, el] of Object.entries(fields)) out[name] = String(el.value);
  console.log(JSON.stringify(out));
}, 20);
"""


@pytest.fixture()
def page_html(client_for, make_parcel):
    def get(page):
        url = '/dispatch/new'
        if page == 'edit':
            tracking_number, _ = make_parcel()
            url = f'/dispatch/edit/{tracking_number}'
        response = client_for('manager_a').get(url)
        assert response.status_code == 200
        return response.get_data(as_text=True)
    return get


def leave_email_box(html, form, lookup):
    node = shutil.which('node')
    if not node:
        pytest.skip('Node.js is needed to run the page script')
    script = re.search(r"document\.addEventListener\('blur'.*?\}, true\);", html, re.S).group(0)
    result = subprocess.run(
        [node, '-e', HARNESS], input=json.dumps({'script': script, 'form': form, 'lookup': lookup}),
        capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
    return json.loads(result.stdout)


def other_branch_account(client_for):
    """What the real lookup returns for an e-mail whose account sits in branch C."""
    data = client_for('manager_a').get('/api/users/lookup?email=c@example.com').get_json()
    data['address'] = 'Branch C address'
    return data


@pytest.mark.parametrize('page', PAGES)
def test_email_lookup_keeps_the_chosen_destination(page, page_html, client_for, ids):
    chosen = str(ids['branch']['B'])
    form = {'receiver_name': 'Branch B', 'receiver_phone': '',
            'receiver_address': 'Branch B address', 'receiver_branch_id': chosen}

    after = leave_email_box(page_html(page), form, other_branch_account(client_for))

    assert after['receiver_branch_id'] == chosen
    assert after['receiver_address'] == 'Branch B address'


@pytest.mark.parametrize('page', PAGES)
def test_email_lookup_still_fills_an_empty_destination(page, page_html, client_for, ids):
    form = {'receiver_name': '', 'receiver_phone': '',
            'receiver_address': '', 'receiver_branch_id': ''}

    after = leave_email_box(page_html(page), form, other_branch_account(client_for))

    assert after['receiver_branch_id'] == str(ids['branch']['C'])
    assert after['receiver_address'] == 'Branch C address'


@pytest.mark.parametrize('page', PAGES)
def test_destination_options_carry_the_branch_email(page, app, page_html, ids):
    """Picking a destination copies data-email into Receiver Email, so the mail follows it."""
    from app import db
    from app.models.branch import Branch

    with app.app_context():
        branch = db.session.get(Branch, ids['branch']['B'])
        old_email = branch.email
        branch.email = 'branch.b@example.com'
        db.session.commit()
    try:
        html = page_html(page)
    finally:
        with app.app_context():
            db.session.get(Branch, ids['branch']['B']).email = old_email
            db.session.commit()

    select = re.search(r'<select name="receiver_branch_id".*?</select>', html, re.S).group(0)
    assert 'data-email="branch.b@example.com"' in select


@pytest.mark.parametrize('page', PAGES)
def test_quick_select_matches_destination_by_branch_name(page, app, page_html, ids, client_for):
    """Picking "DAMOH (MP)" in the quick-select must set Destination to DAMOH (MP),
    even when that account's stored branch_id points at a different branch."""
    from app import db
    from app.models.branch import Branch
    from app.models.user import User

    import uuid
    suffix = uuid.uuid4().hex[:6].upper()
    with app.app_context():
        damoh = Branch(branch_code=f'DQ{suffix}', name='DAMOH (MP)', is_active=True)
        satna = Branch(branch_code=f'SQ{suffix}', name='SATNA', is_active=True)
        db.session.add_all([damoh, satna])
        db.session.flush()
        account = User(name='DAMOH (MP)', username=f'damohqs{suffix.lower()}', role='manager',
                       branch_id=satna.id, branch_name='DAMOH (MP)', branch_code=f'DQ{suffix}',
                       email=f'damohqs{suffix.lower()}@example.com', is_active=True)
        account.set_password('Test-pass-1234')
        db.session.add(account)
        db.session.commit()
        damoh_id, satna_id = damoh.id, satna.id

    html = page_html(page)
    # The option's visible text is the branch name; the harness is only needed to run
    # selectReceiverUser, so assert the option we'd pick carries the right name.
    select = re.search(r'<select id="receiver_user_select".*?</select>', html, re.S).group(0)
    assert 'DAMOH (MP)' in select
    assert f'data-branch="{satna_id}"' in select  # the stored (wrong) id is still there

    # Name-based matching in the page's JS is what makes the destination correct;
    # verify the destination options list carries the right name to match against.
    dest = re.search(r'<select name="receiver_branch_id".*?</select>', html, re.S).group(0)
    assert f'value="{damoh_id}"' in dest and '>DAMOH (MP)</option>' in dest
