"""Read-only report: does each account's branch_id actually match its own branch?

This does NOT change anything in the database. It only prints a report.

Why: fix_stale_branch_name.py assumed branch_id was always correct and only
branch_name/branch_code had drifted. Running it on production showed that
for many accounts branch_id ITSELF points to the wrong branch (e.g. the
Sujangarh login's branch_id pointed at Sri Ganganagar's branch row) -- a
pre-existing data problem, most likely from the original bulk import,
unrelated to the branch_name/code sync bug already fixed in app code.

How it checks: the bulk-branch-import script (app/services/import_service.py)
always creates a branch login's username the same way:

    clean_name = re.sub(r'[^A-Za-z0-9]', '', branch.name)
    branch_username = clean_name.capitalize()

So for a branch-login-looking username, this script works out which branch
that username could only have come from, and compares it with the branch the
account's branch_id actually points to right now.

Usage (run on the server, inside the app's venv, from the app directory):

    venv/bin/python scripts/diagnose_user_branch_mismatch.py
    venv/bin/python scripts/diagnose_user_branch_mismatch.py --json > report.json

This is read-only: no --apply flag exists, on purpose. Any correction needs a
human to look at each case (which branch is really meant) before anything in
the database changes.
"""
import json
import re
import sys
from collections import defaultdict

sys.path.insert(0, '.')

from app import create_app, db
from app.config import Config
from app.models.branch import Branch
from app.models.user import User


def expected_username_for(branch_name):
    clean_name = re.sub(r'[^A-Za-z0-9]', '', branch_name or '')
    return clean_name.capitalize()


def main():
    as_json = '--json' in sys.argv

    app = create_app(Config)
    with app.app_context():
        branches = Branch.query.all()
        # username (as the import would have generated it) -> list of branches that produce it
        username_to_branches = defaultdict(list)
        for b in branches:
            username_to_branches[expected_username_for(b.name).lower()].append(b)

        users = User.query.order_by(User.id.asc()).all()

        mismatches = []      # username matches exactly one branch, but branch_id points elsewhere
        ambiguous = []       # username matches 2+ branches with the same generated username
        unmatched_but_linked = []  # username matches no branch, but the account does have a branch_id (likely a real employee, not a mismatch -- listed for completeness only)
        ok = 0

        for u in users:
            candidates = username_to_branches.get((u.username or '').lower(), [])
            if len(candidates) == 1:
                expected = candidates[0]
                actual = db.session.get(Branch, u.branch_id) if u.branch_id else None
                if actual is None or actual.id != expected.id:
                    mismatches.append({
                        'user_id': u.id, 'username': u.username, 'name': u.name,
                        'expected_branch': {'id': expected.id, 'code': expected.branch_code, 'name': expected.name},
                        'actual_branch': (
                            {'id': actual.id, 'code': actual.branch_code, 'name': actual.name}
                            if actual else None
                        ),
                    })
                else:
                    ok += 1
            elif len(candidates) > 1:
                ambiguous.append({
                    'user_id': u.id, 'username': u.username,
                    'candidate_branches': [{'id': c.id, 'code': c.branch_code, 'name': c.name} for c in candidates],
                })
            elif u.branch_id:
                unmatched_but_linked.append({'user_id': u.id, 'username': u.username, 'branch_id': u.branch_id})

        result = {
            'total_users': len(users),
            'ok_branch_login_matches': ok,
            'mismatches': mismatches,
            'ambiguous_username_matches_multiple_branches': ambiguous,
            'unmatched_username_but_has_branch_id': unmatched_but_linked,
        }

        if as_json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return

        print(f"Checked {len(users)} accounts. {ok} branch-login accounts already match their own branch correctly.\n")

        if mismatches:
            print(f"=== {len(mismatches)} account(s) whose branch_id does NOT point to their own branch ===\n")
            for m in mismatches:
                exp = m['expected_branch']
                act = m['actual_branch']
                act_str = f"{act['name']} (id={act['id']}, code={act['code']})" if act else "no branch linked"
                print(f"  id={m['user_id']} {m['username']!r} ({m['name']!r})")
                print(f"      should be linked to : {exp['name']} (id={exp['id']}, code={exp['code']})")
                print(f"      is actually linked to: {act_str}")
            print()

        if ambiguous:
            print(f"=== {len(ambiguous)} username(s) that could match more than one branch (same generated name) ===\n")
            for a in ambiguous:
                names = ", ".join(f"{c['name']} (id={c['id']}, code={c['code']})" for c in a['candidate_branches'])
                print(f"  id={a['user_id']} {a['username']!r} -> could be: {names}")
            print()

        if unmatched_but_linked:
            print(f"=== {len(unmatched_but_linked)} account(s) with a branch_id but a username that isn't a branch-login name ===")
            print("    (expected for individual/employee accounts like 'ravi@lifc' -- not necessarily a problem)\n")

        print("Nothing in the database was changed. Review the mismatches above with whoever knows these "
              "branches before correcting any branch_id.")


if __name__ == '__main__':
    main()
