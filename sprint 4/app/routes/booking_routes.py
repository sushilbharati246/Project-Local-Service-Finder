
from flask import Blueprint
from app.controllers.auth_controller import login_required
from app.controllers.booking_controller import BookingController
from app.controllers.booking_management_controller import BookingManagementController
from app.controllers.reschedule_availability_controller import RescheduleAvailabilityController
from app.controllers.tracking_controller import TrackingController

c = BookingController()
management = BookingManagementController()
availability = RescheduleAvailabilityController()
tracking = TrackingController()

booking_bp = Blueprint('booking', __name__)

booking_bp.add_url_rule('/book/<int:provider_id>', endpoint='book', view_func=login_required('user')(c.book), methods=['GET', 'POST'])
booking_bp.add_url_rule('/provider/requests', endpoint='incoming', view_func=login_required('provider')(c.incoming))
booking_bp.add_url_rule('/provider/requests/<int:booking_id>/decision', endpoint='decide', view_func=login_required('provider')(c.decide), methods=['POST'])
booking_bp.add_url_rule('/provider/requests/<int:booking_id>/complete', endpoint='complete', view_func=login_required('provider')(c.complete), methods=['POST'])
booking_bp.add_url_rule('/my-bookings', endpoint='my_bookings', view_func=login_required('user')(c.my_bookings))
booking_bp.add_url_rule('/booking/updates', endpoint='updates', view_func=login_required()(c.updates))
booking_bp.add_url_rule('/booking/<int:booking_id>/photo', endpoint='photo', view_func=login_required()(c.photo))

# US 5.3 Part 1 — read-only customer management page.
booking_bp.add_url_rule('/my-bookings/<int:booking_id>', endpoint='manage',
                        view_func=login_required('user')(management.details), methods=['GET'])

# US 5.3 Part 2 — validate a cancellation request without modifying the booking.
booking_bp.add_url_rule('/my-bookings/<int:booking_id>/cancellation-preview',
                        endpoint='cancellation_preview',
                        view_func=login_required('user')(management.cancellation_preview), methods=['POST'])

# US 5.3 Part 3 — explicit confirmation; revalidates policy under a database lock.
booking_bp.add_url_rule('/my-bookings/<int:booking_id>/cancel', endpoint='cancel',
                        view_func=login_required('user')(management.cancel), methods=['POST'])

# US 5.3 Part 4 — narrow rescheduling source; the provider publishes exact starts.
booking_bp.add_url_rule('/provider/reschedule-slots', endpoint='reschedule_slots',
                        view_func=login_required('provider')(availability.provider_slots), methods=['GET'])
booking_bp.add_url_rule('/provider/reschedule-slots/add', endpoint='add_reschedule_slot',
                        view_func=login_required('provider')(availability.add_slot), methods=['POST'])
booking_bp.add_url_rule('/provider/reschedule-slots/<int:slot_id>/remove', endpoint='remove_reschedule_slot',
                        view_func=login_required('provider')(availability.remove_slot), methods=['POST'])
booking_bp.add_url_rule('/my-bookings/<int:booking_id>/reschedule-times', endpoint='reschedule_times',
                        view_func=login_required('user')(availability.customer_times), methods=['GET'])

# US 5.3 Part 6 — customer selection preview. No booking writes.
booking_bp.add_url_rule('/my-bookings/<int:booking_id>/reschedule-preview',
                        endpoint='reschedule_preview',
                        view_func=login_required('user')(availability.preview), methods=['POST'])

# US 5.3 Part 7 — apply only the reviewed change on explicit confirmation.
booking_bp.add_url_rule('/my-bookings/<int:booking_id>/reschedule',
                        endpoint='reschedule',
                        view_func=login_required('user')(availability.confirm), methods=['POST'])

# US 8.2 Part 2 — the provider starts travelling to a confirmed booking.
booking_bp.add_url_rule('/provider/requests/<int:booking_id>/start-travel', endpoint='start_travel',
                        view_func=login_required('provider')(tracking.start_travel), methods=['POST'])

# US 8.2 Part 3 — the provider's browser sends its position while travelling.
booking_bp.add_url_rule('/provider/requests/<int:booking_id>/location', endpoint='send_location',
                        view_func=login_required('provider')(tracking.send_location), methods=['POST'])

# US 8.2 Part 4 — the customer's tracking page, its JSON feed and the destination pin.
booking_bp.add_url_rule('/my-bookings/<int:booking_id>/track', endpoint='track',
                        view_func=login_required('user')(tracking.track_page), methods=['GET'])
booking_bp.add_url_rule('/my-bookings/<int:booking_id>/tracking', endpoint='tracking_data',
                        view_func=login_required('user')(tracking.tracking_data), methods=['GET'])
booking_bp.add_url_rule('/my-bookings/<int:booking_id>/destination', endpoint='set_destination',
                        view_func=login_required('user')(tracking.set_destination), methods=['POST'])

# US 8.2 Part 6 — the provider reports arrival; tracking stops.
booking_bp.add_url_rule('/provider/requests/<int:booking_id>/arrived', endpoint='arrived',
                        view_func=login_required('provider')(tracking.arrived), methods=['POST'])
