"""One-off clean-up: two branches/accounts should never share one contact e-mail.

The Accounts & Logins -> Contact column showed the same e-mail on more than one
branch login (and the same thing could happen on Branch.email). New saves are
now blocked (see app/routes/admin.py and app/services/import_service.py), but
rows created before that fix still have the duplicate stored.

For each e-mail used by more than one row, this script keeps it on the FIRST
row (lowest id = created earliest) and clears it (sets to '') on every later
row. It never deletes an account or a branch — only blanks the Contact field.

Only branch-login accounts (role='manager') are deduplicated on the User side
— an individual/employee account is never touched even if it happens to share
an e-mail with a branch (e.g. a shared general mailbox).

Usage (run on the server, inside the app's venv, from the app directory):

    venv/bin/python scripts/clear_duplicate_contact_emails.py            # dry run: only prints what WOULD change
    venv/bin/python scripts/clear_duplicate_contact_emails.py --apply    # actually saves the change

To leave a specific row alone for now (e.g. you want to check by hand which
of two different-looking branches has the right e-mail), skip its id:

    venv/bin/python scripts/clear_duplicate_contact_emails.py --exclude-user-id=150
    venv/bin/python scripts/clear_duplicate_contact_emails.py --exclude-branch-id=63

Always take a database backup first (see Handover.md section 7) and run the
dry run before --apply.
"""
import sys
from collections import defaultdict

sys.path.insert(0, '.')

from app import create_app, db
from app.config import Config
from app.models.branch import Branch
from app.models.user import User


def find_duplicates(model, email_attr='email', label_attrs=('name',), extra_filter=None, exclude_ids=()):
    """Return {email_lower: [row, row, ...]} for e-mails used by 2+ rows, oldest first."""
    query = model.query.filter(getattr(model, email_attr) != '', getattr(model, email_attr).isnot(None))
    if extra_filter is not None:
        query = query.filter(extra_filter)
    rows = query.order_by(model.id.asc()).all()
    groups = defaultdict(list)
    for r in rows:
        if r.id in exclude_ids:
            continue
        value = (getattr(r, email_attr) or '').strip()
        if value:
            groups[value.lower()].append(r)
    return {k: v for k, v in groups.items() if len(v) > 1}


def describe(row, label_attrs):
    bits = [getattr(row, a, None) for a in label_attrs]
    return f"id={row.id} " + " ".join(str(b) for b in bits if b)


def _ids_from_flag(flag_prefix):
    ids = set()
    for arg in sys.argv:
        if arg.startswith(flag_prefix):
            try:
                ids.add(int(arg[len(flag_prefix):]))
            except ValueError:
                pass
    return ids


def main():
    apply_changes = '--apply' in sys.argv
    exclude_user_ids = _ids_from_flag('--exclude-user-id=')
    exclude_branch_ids = _ids_from_flag('--exclude-branch-id=')

    app = create_app(Config)
    with app.app_context():
        changed = []

        jobs = (
            (User, ('username', 'name'), User.role == 'manager', exclude_user_ids),
            (Branch, ('branch_code', 'name'), None, exclude_branch_ids),
        )
        for model, label_attrs, extra_filter, exclude_ids in jobs:
            dups = find_duplicates(model, label_attrs=label_attrs, extra_filter=extra_filter, exclude_ids=exclude_ids)
            for email, rows in dups.items():
                keeper, losers = rows[0], rows[1:]
                print(f"\n[{model.__name__}] e-mail '{email}' used by {len(rows)} rows:")
                print(f"  KEEP   {describe(keeper, label_attrs)}")
                for loser in losers:
                    print(f"  CLEAR  {describe(loser, label_attrs)}")
                    changed.append((model.__name__, loser))

        if not changed:
            print("No duplicate contact e-mails found. Nothing to do.")
            return

        print(f"\n{len(changed)} row(s) would have their e-mail cleared.")

        if not apply_changes:
            print("\nDRY RUN ONLY — nothing was saved. Re-run with --apply to make this change.")
            return

        for _, row in changed:
            row.email = ''
        db.session.commit()
        print(f"\nDone: cleared the e-mail on {len(changed)} row(s). The first/oldest row for each e-mail was left unchanged.")


if __name__ == '__main__':
    main()
