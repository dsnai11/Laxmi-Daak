"""One-off clean-up: two branches/accounts should never share one contact e-mail.

The Accounts & Logins -> Contact column showed the same e-mail on more than one
branch login (and the same thing could happen on Branch.email). New saves are
now blocked (see app/routes/admin.py and app/services/import_service.py), but
rows created before that fix still have the duplicate stored.

For each e-mail used by more than one row, this script keeps it on the FIRST
row (lowest id = created earliest) and clears it (sets to '') on every later
row. It never deletes an account or a branch — only blanks the Contact field.

Usage (run on the server, inside the app's venv, from the app directory):

    venv/bin/python scripts/clear_duplicate_contact_emails.py            # dry run: only prints what WOULD change
    venv/bin/python scripts/clear_duplicate_contact_emails.py --apply    # actually saves the change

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


def find_duplicates(model, email_attr='email', label_attrs=('name',)):
    """Return {email_lower: [row, row, ...]} for e-mails used by 2+ rows, oldest first."""
    rows = model.query.filter(getattr(model, email_attr) != '', getattr(model, email_attr).isnot(None)).order_by(model.id.asc()).all()
    groups = defaultdict(list)
    for r in rows:
        value = (getattr(r, email_attr) or '').strip()
        if value:
            groups[value.lower()].append(r)
    return {k: v for k, v in groups.items() if len(v) > 1}


def describe(row, label_attrs):
    bits = [getattr(row, a, None) for a in label_attrs]
    return f"id={row.id} " + " ".join(str(b) for b in bits if b)


def main():
    apply_changes = '--apply' in sys.argv

    app = create_app(Config)
    with app.app_context():
        changed = []

        for model, label_attrs in ((User, ('username', 'name')), (Branch, ('branch_code', 'name'))):
            dups = find_duplicates(model, label_attrs=label_attrs)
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
