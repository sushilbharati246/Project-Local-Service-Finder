"""Database test + demo data for US 9.1.

Run:  python test_model.py
- requires setup.sql to have been executed first
- adds demo admin / users / providers (with placeholder ID documents)
Demo logins (password for all: Password@123):
    admin@lsf.com      (admin)
    ram@lsf.com        (provider - pending)
    sita@lsf.com       (provider - pending)
    hari@lsf.com       (provider - approved)
    user@lsf.com       (normal user)
"""
import os
import struct
import zlib

from werkzeug.security import generate_password_hash

from app import create_app
from app.models.base_model import get_db
from app.models.provider import ProfileModel
from app.models.provider import ProviderModel
from app.models.user import UserModel


def tiny_png(path, rgb):
    """Write a small valid PNG so the document viewer has something to show."""
    w = h = 200
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def seed(app):
    pw = generate_password_hash("Password@123")
    with app.app_context():
        if UserModel().get_by_email("admin@lsf.com"):
            print("Demo data already exists - nothing to add.")
            return
        UserModel().create("Site Admin", "admin@lsf.com", "9800000000", pw, "admin")
        UserModel().create("Nita User", "user@lsf.com", "9800000001", pw, "user")
        demo = [("Ram Thapa", "ram@lsf.com", "Plumber", 6, "Kathmandu", "pending", (70, 130, 180)),
                ("Sita Gurung", "sita@lsf.com", "Electrician", 4, "Lalitpur", "pending", (180, 110, 70)),
                ("Hari Karki", "hari@lsf.com", "Tutor", 8, "Bhaktapur", "approved", (90, 160, 100))]
        for i, (name, email, cat, exp, loc, status, colour) in enumerate(demo, start=1):
            uid = UserModel().create(name, email, "98000001%02d" % i, pw, "provider")
            pid = ProviderModel().create(uid, cat, exp, loc, "98000001%02d" % i)
            for kind in ("id", "certificate"):
                stored = f"demo_{pid}_{kind}.png"
                tiny_png(os.path.join(app.config["UPLOAD_FOLDER"], stored), colour)
                ProviderModel().add_document(pid, kind, f"{name.split()[0]}_{kind}.png", stored)
            if status == "approved":
                ProviderModel().set_verification(pid, "approved", UserModel().get_by_email("admin@lsf.com")["id"])
        print("Demo data added. Log in with admin@lsf.com / Password@123")


def seed_profiles(app):
    """US 4.1 demo data: photo, services, portfolio and reviews (safe to re-run)."""
    pw = generate_password_hash("Password@123")
    with app.app_context():
        if get_db().query("SELECT id FROM provider_services LIMIT 1", one=True):
            print("Profile demo data already exists - nothing to add.")
            return
        reviewers = []
        for name, email in [("Nita User", "user@lsf.com"), ("Anil Shrestha", "anil@lsf.com"),
                            ("Mina Rai", "mina@lsf.com")]:
            u = UserModel().get_by_email(email) or UserModel().get_by_id(
                UserModel().create(name, email, "9811111111", pw, "user"))
            reviewers.append(u["id"])
        data = {
            "ram@lsf.com": ([("Pipe leak repair", "Fix leaking taps and pipes", 800),
                             ("Bathroom fitting", "Install taps, showers and basins", 2500)],
                            [(5, "Fixed the leak in 30 minutes. Very polite."), (4, "Good work, arrived on time.")]),
            "sita@lsf.com": ([("Wiring check", "Home safety inspection", 1200)], []),
            "hari@lsf.com": ([("Maths tuition (Class 8-10)", "1 hour at your home", 700),
                              ("Science tuition", "Physics and chemistry basics", 700)],
                             [(5, "My son's marks improved a lot."), (5, "Patient teacher."), (4, "Clear explanations.")]),
        }
        colours = [(70, 130, 180), (200, 120, 60), (90, 160, 100), (150, 90, 170)]
        for email, (services, reviews) in data.items():
            prov = get_db().query("SELECT p.id FROM providers p JOIN users u ON u.id = p.user_id "
                                  "WHERE u.email = %s", (email,), one=True)
            if not prov:
                continue
            pid = prov["id"]
            for name, desc, price in services:
                ProfileModel().add_service(pid, name, desc, price)
            for i, (rating, comment) in enumerate(reviews):
                ProfileModel().add_review(pid, reviewers[i % len(reviewers)], rating, comment)
            stored = f"photo_{pid}.png"
            tiny_png(os.path.join(app.config["UPLOAD_FOLDER"], stored), colours[pid % 4])
            ProfileModel().add_media(pid, "photo", stored)
            for n in (1, 2):
                stored = f"portfolio_{pid}_{n}.png"
                tiny_png(os.path.join(app.config["UPLOAD_FOLDER"], stored), colours[(pid + n) % 4])
                ProfileModel().add_media(pid, "portfolio", stored, f"Past work {n}")
        print("Profile demo data added (services, photos, portfolio, reviews).")


if __name__ == "__main__":
    application = create_app()
    with application.app_context():
        get_db().query("SELECT 1", one=True)
    print("Database connection OK (MySQL)")
    seed(application)
    seed_profiles(application)
