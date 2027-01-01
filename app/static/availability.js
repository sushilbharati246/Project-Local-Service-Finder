'use strict';

class DayRow {
    constructor(row) {
        this.box = row.querySelector('[type="checkbox"]');
        this.times = row.querySelectorAll('[type="time"]');
        this.box.addEventListener('change', () => this.update());
        this.update();
    }
    update() { this.times.forEach((input) => { input.disabled = !this.box.checked; }); }
}

class TimeOffForm {
    constructor(box) {
        this.box = box;
        this.times = box.form.querySelectorAll('[data-partial]');
        box.addEventListener('change', () => this.update());
        this.update();
    }
    update() {
        this.times.forEach((input) => {
            input.disabled = this.box.checked;
            input.required = !this.box.checked;
        });
    }
}

// Booking page: stops a time outside the provider's availability.
class BookingTimeCheck {
    constructor(form) {
        this.url = form.dataset.availabilityUrl;
        this.date = form.querySelector('[name="date"]');
        this.time = form.querySelector('[name="time"]');
        this.note = form.querySelector('[data-availability-note]');
        this.day = null;
        this.date.addEventListener('change', () => this.load());
        this.time.addEventListener('input', () => this.check());
        this.load();
    }
    async load() {
        const wanted = this.date.value;
        this.day = null;
        this.check();
        if (!wanted) return;
        try {
            const response = await fetch(`${this.url}?date=${encodeURIComponent(wanted)}`);
            if (response.ok && wanted === this.date.value) this.day = await response.json();
        } catch (error) {
            return;  // the server checks again when the form is sent
        }
        this.check();
    }
    check() {
        const day = this.day;
        const time = this.time.value;
        let problem = '';
        if (day && day.closed) {
            problem = this.note.dataset.closed;
        } else if (day && time && ((day.start && (time < day.start || time >= day.end))
                || day.blocked.some(([from, to]) => time >= from && time < to))) {
            problem = this.note.dataset.unavailable;
        }
        this.time.setCustomValidity(problem);
        const hours = day && day.start && !day.closed ? `${day.start} - ${day.end}` : '';
        const off = day ? day.blocked.map(([from, to]) => `${from} - ${to}`).join(', ') : '';
        this.note.textContent = problem || [hours, off && `${this.note.dataset.blocked} ${off}`].filter(Boolean).join('. ');
    }
}

document.querySelectorAll('[data-day-row]').forEach((row) => new DayRow(row));
document.querySelectorAll('[data-whole-day]').forEach((box) => new TimeOffForm(box));
document.querySelectorAll('[data-availability-url]').forEach((form) => new BookingTimeCheck(form));
