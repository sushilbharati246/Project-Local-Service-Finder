"""Optional US 5.3 read-only MySQL check. Run with python check_us53_mysql.py."""
from app import create_app
from app.models.base_model import get_db
from app.models.booking import BookingModel
from app.models.reschedule_availability import RescheduleAvailabilityModel


def check_schema(db):
    required = {
        'bookings': {'id', 'customer_id', 'provider_id', 'reference', 'service_date',
                     'service_time', 'status', 'cancellation_reason', 'cancelled_at'},
        'provider_reschedule_slots': {'id', 'provider_id', 'starts_at', 'created_at'},
        'notifications': {'id', 'user_id', 'title', 'message', 'created_at', 'is_read'},
        'providers': {'id', 'user_id', 'verification_status'},
        'users': {'id', 'role', 'status'},
    }
    rows = db.query("""SELECT t.TABLE_NAME AS tbl, t.ENGINE AS engine,
                       c.COLUMN_NAME AS col, c.COLUMN_TYPE AS kind
                       FROM information_schema.TABLES t
                       JOIN information_schema.COLUMNS c
                         ON c.TABLE_SCHEMA=t.TABLE_SCHEMA AND c.TABLE_NAME=t.TABLE_NAME
                       WHERE t.TABLE_SCHEMA=DATABASE()
                         AND t.TABLE_NAME IN ('bookings','provider_reschedule_slots',
                                              'notifications','providers','users')""")
    issues = []
    for name, expected in required.items():
        table = [row for row in rows if row['tbl'] == name]
        if not table:
            issues.append(f'Missing or inaccessible table {name}')
            continue
        missing = expected - {row['col'] for row in table}
        if missing:
            issues.append(f"{name} is missing {', '.join(sorted(missing))}")
        if table[0]['engine'] != 'InnoDB':
            issues.append(f'Check the storage engine for {name}. Expected InnoDB.')
        if name == 'bookings':
            for row in table:
                if row['col'] == 'status' and row['kind'].lower().startswith('enum('):
                    for status in ('pending', 'confirmed', 'declined', 'cancelled'):
                        if ("'" + status + "'") not in row['kind']:
                            issues.append(f'bookings.status does not allow {status}')
    return issues


def main():
    app = create_app()
    with app.app_context():
        db = get_db()
        issues = check_schema(db)
        if issues:
            for issue in issues:
                print('CHECK -', issue)
            raise SystemExit('Review the selected database and the earlier Part 3 and 4 setup.')
        print('PASS - Required columns, booking status choices and InnoDB tables.')
        # Exercise the real read queries. Never print customer data or issue a change.
        model = BookingModel()
        row = db.query("""SELECT id, customer_id FROM bookings
                          WHERE status IN ('pending','confirmed')
                            AND TIMESTAMP(service_date,service_time)>NOW()
                          ORDER BY id DESC LIMIT 1""", one=True)
        if not row:
            print('SKIP - No future pending or confirmed booking to test availability.')
            return
        booking = model.get_for_customer(row['id'], row['customer_id'])
        if not booking:
            raise SystemExit('CHECK - Booking details unavailable. Check the linked accounts.')
        model.customer_updates(row['customer_id'])
        slots = RescheduleAvailabilityModel().available_for_booking(booking)
        print('PASS - Booking details, status feed and availability queries ran.')
        print('Available starts for one upcoming booking:', len(slots))


if __name__ == '__main__':
    main()
