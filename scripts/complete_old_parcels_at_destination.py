"""One-time repair: parcels already scanned at their destination branch.

New rule (scan route): a receive or out-for-delivery scan by the parcel's
destination branch completes the parcel. Parcels scanned that way BEFORE the
rule existed are still In Transit. This marks them Delivered (archived), using
the time of that destination scan as the delivery time.

Only parcels that are still pending/in-transit and not archived are touched.
Dry run is the default; nothing is saved unless --apply is given.

    venv/bin/python scripts/complete_old_parcels_at_destination.py           # dry run
    venv/bin/python scripts/complete_old_parcels_at_destination.py --apply   # save

Take a database backup first (Handover.md section 7).
"""
import sys
from datetime import datetime

sys.path.insert(0, '.')

from app import create_app, db
from app.config import Config
from app.models.parcel import Parcel
from app.models.scan_log import ScanLog


def main():
    apply_changes = '--apply' in sys.argv
    app = create_app(Config)
    with app.app_context():
        parcels = Parcel.query.filter(
            Parcel.status.in_(['pending', 'in_transit']),
            Parcel.receiver_branch_id != None,
        ).all()

        plan = []
        for p in parcels:
            if p.is_archived:
                continue
            scan = (ScanLog.query
                    .filter(ScanLog.parcel_id == p.id,
                            ScanLog.branch_id == p.receiver_branch_id,
                            ScanLog.action.in_(['received', 'out_for_delivery']))
                    .order_by(ScanLog.timestamp.desc())
                    .first())
            if scan:
                plan.append((p, scan))

        print("Parcels to mark Delivered: %d" % len(plan))
        for p, scan in plan:
            print("  %-18s %-10s dest=%-20s scanned=%s by %s (%s)" % (
                p.tracking_number, p.status, (p.receiver_branch_name or p.receiver_branch_id),
                scan.timestamp, scan.employee_name, scan.action))

        if not apply_changes:
            print()
            print("DRY RUN ONLY -- nothing saved. Re-run with --apply.")
            return

        for p, scan in plan:
            p.status = 'delivered'
            p.delivered_at = scan.timestamp or datetime.utcnow()
            p.is_archived = True
            p.archived_at = datetime.utcnow()
        db.session.commit()
        print()
        print("Saved: %d parcel(s) marked Delivered." % len(plan))


if __name__ == '__main__':
    main()
