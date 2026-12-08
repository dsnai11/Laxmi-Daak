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



QUICK_SELECT_HARNESS = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const src = input.html;
const start = src.indexOf('function selectReceiverUser(selectEl) {');
const end = src.indexOf('// Auto-fill Sender Address from Source Branch selection');
if (start < 0 || end < 0) throw new Error('selectReceiverUser not found');
const els = {};
function field(id) { els[id] = { value: '', style: {}, dataset: {} }; return els[id]; }
function opt(o) {
  return { value: o.value, text: o.text,
           getAttribute: (n) => (o.attrs[n] !== undefined ? o.attrs[n] : null) };
}
const branchOpts = input.branchOptions.map(opt);
els.receiverBranchSelect = { options: branchOpts, selectedIndex: 0, value: '' };
field('receiverNameInput'); field('receiverPhoneInput');
field('receiverEmailInput'); field('receiverAddressTextarea');
global.document = {
  getElementById: (id) => els[id] || null,
  querySelector: () => null,
};
global.setTimeout = () => 0;
global.alert = () => {};
eval(src.slice(start, end));
const userSelect = { selectedIndex: 0, options: [opt(input.userOption)] };
selectReceiverUser(userSelect);
const b = els.receiverBranchSelect;
console.log(JSON.stringify({
  destination: b.options[b.selectedIndex].text,
  destinationValue: b.options[b.selectedIndex].value,
  address: els.receiverAddressTextarea.value,
}));
"""


def _run_quick_select(html, user_name, user_branch_id, branch_options, branch_address):
    node = shutil.which('node')
    if not node:
        pytest.skip('Node.js is needed to run the page script')
    payload = {
        'html': html,
        'branchOptions': [
            {'value': v, 'text': t, 'attrs': {'data-address': branch_address.get(v, ''),
                                              'data-phone': '', 'data-email': '',
                                              'data-state': 'Madhya Pradesh'}}
            for v, t in branch_options
        ],
        'userOption': {'value': '999', 'text': user_name, 'attrs': {
            'data-name': user_name, 'data-email': '', 'data-phone': '',
            'data-branch': str(user_branch_id), 'data-department': '',
            'data-address': ''}},
    }
    result = subprocess.run([node, '-e', QUICK_SELECT_HARNESS], input=json.dumps(payload),
                            capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
    return json.loads(result.stdout)


@pytest.mark.parametrize('page', ['new'])
def test_quick_select_destination_follows_the_picked_branch_name(page, page_html):
    """Real case: 'SATNA (MP)' account whose stored branch_id points at MAIHAR.
    Picking it must set Destination to SATNA (the branch it is named after),
    not MAIHAR, and must use SATNA's address."""
    html = page_html(page)
    branches = [('1', 'JAIPUR HO'), ('7', 'Satna'), ('9', 'Maihar')]
    addresses = {'7': 'Satna address', '9': 'Maihar address'}

    after = _run_quick_select(html, 'SATNA (MP)', 9, branches, addresses)

    assert after['destination'] == 'Satna'
    assert after['destinationValue'] == '7'
    assert after['address'] == 'Satna address'


@pytest.mark.parametrize('page', ['new'])
def test_quick_select_exact_name_match_still_wins(page, page_html):
    """When the account name equals a branch name exactly, that branch is chosen
    even though its stored branch_id points somewhere else."""
    html = page_html(page)
    branches = [('1', 'JAIPUR HO'), ('7', 'Satna'), ('9', 'Maihar')]
    addresses = {'7': 'Satna address', '9': 'Maihar address'}

    after = _run_quick_select(html, 'Maihar', 7, branches, addresses)

    assert after['destination'] == 'Maihar'
    assert after['address'] == 'Maihar address'


@pytest.mark.parametrize('page', ['new'])
def test_unknown_account_name_never_picks_its_stored_branch(page, page_html):
    """Real case: account 'Anupgarh' has no branch of that name, but its stored branch_id
    points at Ahilyanagar. Destination must stay empty, not become Ahilyanagar."""
    html = page_html(page)
    branches = [('', '-- Select Destination --'), ('1', 'JAIPUR HO'), ('9', 'Ahilyanagar')]
    addresses = {'9': 'Ahilyanagar address'}

    after = _run_quick_select(html, 'Anupgarh', 9, branches, addresses)

    assert after['destinationValue'] == ''
    assert after['address'] == ''
