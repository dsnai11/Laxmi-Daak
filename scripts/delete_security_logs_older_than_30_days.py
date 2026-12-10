"""Delete security audit log entries older than 30 days (permanent).

Dry run is the default: it only counts. Nothing is deleted unless --apply is given.

    venv/bin/python scripts/delete_security_logs_older_than_30_days.py           # dry run
    venv/bin/python scripts/delete_security_logs_older_than_30_days.py --apply   # delete

Take a database backup first (Handover.md section 7). Deleted rows cannot be recovered.
"""
import sys
from datetime import datetime, timedelta

sys.path.insert(0, '.')

from app import create_app, db
from app.config import Config
from app.models.security_log import SecurityLog


def main():
    apply_changes = '--apply' in sys.argv
    app = create_app(Config)
    with app.app_context():
        cutoff = datetime.utcnow() - timedelta(days=30)
        q = SecurityLog.query.filter(SecurityLog.timestamp < cutoff)
        total = SecurityLog.query.count()
        old = q.count()
        print("Security log entries in total: %d" % total)
        print("Older than 30 days (before %s UTC): %d" % (cutoff.strftime('%Y-%m-%d %H:%M'), old))
        print("Entries that would remain: %d" % (total - old))
        if not apply_changes:
            print()
            print("DRY RUN ONLY -- nothing deleted. Re-run with --apply.")
            return
        q.delete(synchronize_session=False)
        db.session.commit()
        print()
        print("Deleted %d entries." % old)


if __name__ == '__main__':
    main()
