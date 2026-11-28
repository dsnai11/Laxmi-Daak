"""Before saving, the form asks again if the receiver looks like another branch's.

Real case: Receiver Name said FATEHPUR but the Destination Branch was Ajeetgarh.
"""
import json
import re
import shutil
import subprocess

import pytest

# Runs the page's own submit check against a tiny fake form
HARNESS = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let onSubmit, asked = null, stopped = false;
const options = input.branches.map(([value, text, email]) =>
  ({ value, text, getAttribute: (a) => a === 'data-email' ? email : null }));
const select = {
  options, selectedIndex: options.findIndex((o) => o.value === input.chosen),
  form: { addEventListener: (type, fn) => { if (type === 'submit') onSubmit = fn; } },
};
const fields = { receiver_branch_id: select,
  receiver_name: { value: input.name }, receiver_email: { value: input.email } };
global.document = { querySelector: (s) => fields[s.match(/name="(\w+)"/)[1]] || null };
global.window = { confirm: (message) => { asked = message; return input.answer; } };
eval(input.script);
onSubmit({ preventDefault: () => { stopped = true; } });
console.log(JSON.stringify({ asked, stopped }));
"""

BRANCHES = [['', '-- Select Destination --', None],
            ['1', 'AJEETGARH', 'ajeetgarh@example.com'],
            ['2', 'FATEHPUR', 'fatehpur@example.com'],
            ['3', 'SIKAR', 'shared@example.com'],
            ['4', 'CHOMU', 'shared@example.com']]


@pytest.fixture(params=['new', 'edit'])
def submit(request, client_for, make_parcel):
    url = '/dispatch/new'
    if request.param == 'edit':
        url = f'/dispatch/edit/{make_parcel()[0]}'
    html = client_for('manager_a').get(url).get_data(as_text=True)

    def run(chosen, name, email, answer=False):
        node = shutil.which('node')
        if not node:
            pytest.skip('Node.js is needed to run the page script')
        found = re.search(r'<script id="destinationCheck">(.*?)</script>', html, re.S)
        assert found, 'the form has no destination check'
        data = {'script': found.group(1), 'branches': BRANCHES, 'chosen': chosen,
                'name': name, 'email': email, 'answer': answer}
        result = subprocess.run([node, '-e', HARNESS], input=json.dumps(data),
                                capture_output=True, text=True, encoding='utf-8',
                                timeout=30, check=True)
        return json.loads(result.stdout)
    return run


def test_receiver_named_after_another_branch_is_questioned(submit):
    result = submit('1', ' Fatehpur ', 'ajeetgarh@example.com')

    assert 'AJEETGARH' in result['asked'] and 'FATEHPUR' in result['asked']
    assert result['stopped']


def test_email_of_another_branch_is_questioned(submit):
    result = submit('2', 'FATEHPUR', 'Ajeetgarh@Example.com')

    assert 'FATEHPUR' in result['asked'] and 'AJEETGARH' in result['asked']
    assert result['stopped']


def test_saves_when_the_user_confirms(submit):
    result = submit('1', 'FATEHPUR', '', answer=True)

    assert result['asked'] and not result['stopped']


@pytest.mark.parametrize('chosen,name,email', [
    ('2', 'FATEHPUR', 'fatehpur@example.com'),
    ('2', 'Ravi Kumar', 'ravi@example.com'),
    ('4', 'Ravi Kumar', 'shared@example.com'),  # mailbox used by the chosen branch too
    ('2', 'FATEHPUR', ''),
])
def test_normal_dispatch_is_not_interrupted(submit, chosen, name, email):
    assert submit(chosen, name, email) == {'asked': None, 'stopped': False}
