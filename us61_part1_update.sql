USE local_service_finder_merged;

ALTER TABLE bookings
MODIFY COLUMN status ENUM(
    'pending',
    'confirmed',
    'declined',
    'cancelled',
    'completed'
) NOT NULL DEFAULT 'pending';

SHOW COLUMNS FROM bookings LIKE 'status';