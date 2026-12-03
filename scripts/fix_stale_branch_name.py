"""One-off repair: User.branch_name/branch_code must always match User.branch_id.

Root cause (fixed in app/routes/admin.py): Accounts -> Edit updated
branch_id but never updated branch_name/branch_code. Several pages —
most visibly the "Quick Select Registered Receiver" dropdown on New
Dispatch — show branch_name/branch_code as the label but select the
destination branch by branch_id. Once those two drifted apart for an
account, picking it from the dropdown showed one branch's name while it
actually filled in a different (wrong) destination branch.

This script recomputes branch_name/branch_code from the user's real
branch_id for every account, and reports any account where they were
wrong before fixing it. It never changes branch_id itself.

*** DO NOT run --apply yet. ***
A dry run on production (2026-12-03) showed branch_id ITSELF is wrong for
many accounts (not just branch_name/branch_code), likely from the original
bulk import -- e.g. the Sujangarh login's branch_id pointed at Sri
Ganganagar's branch row, not Sujangarh's. Applying this script as-is would
make the (wrong) branch_name match the (wrong) branch_id, hiding the real
problem instead of fixing it. Run scripts/diagnose_user_branch_mismatch.py
first (read-only) and have a human confirm the right branch_id for every
account it flags before correcting branch_id by hand (Accounts -> Edit) or
writing a second, narrowly-targeted script for the confirmed cases.

Usage (run on the server, inside the app's venv, from the app directory):

    venv/bin/python scripts/fix_stale_branch_name.py            # dry run
    venv/bin/python scripts/fix_stale_branch_name.py --apply     # DO NOT RUN YET -- see above

Always take a database backup first (see Handover.md section 7) and run the
dry run before --apply.
"""
import sys

sys.path.insert(0, '.')

from app import create_app, db
from app.config import Config
from app.models.branch import Branch
from app.models.user import User


def main():
    apply_changes = '--apply' in sys.argv

    app = create_app(Config)
    with app.app_context():
        users = User.query.filter(User.branch_id != None).all()
        mismatched = []

        for u in users:
            branch = db.session.get(Branch, u.branch_id)
            correct_name = branch.name if branch else ''
            correct_code = branch.branch_code if branch else ''
            if (u.branch_name or '') != correct_name or (u.branch_code or '') != correct_code:
                mismatched.append((u, correct_name, correct_code))

        if not mismatched:
            print("No stale branch_name/branch_code found. Nothing to do.")
            return

        print(f"{len(mismatched)} account(s) have a branch_name/branch_code that doesn't match their branch_id:\n")
        for u, correct_name, correct_code in mismatched:
            print(f"  id={u.id} {u.username!r}: was branch_name={u.branch_name!r} branch_code={u.branch_code!r}"
                  f"  ->  branch_name={correct_name!r} branch_code={correct_code!r}")

        if not apply_changes:
            print("\nDRY RUN ONLY — nothing was saved. Re-run with --apply to make this change.")
            return

        for u, correct_name, correct_code in mismatched:
            u.branch_name = correct_name
            u.branch_code = correct_code
        db.session.commit()
        print(f"\nDone: fixed branch_name/branch_code on {len(mismatched)} account(s).")


if __name__ == '__main__':
    main()
