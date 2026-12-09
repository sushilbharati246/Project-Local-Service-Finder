"""Database test + demo data for US 9.1.

Run:  python testbd.py
- creates the tables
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
from app.models.providermodel import ProviderModel
from app.models.usermodel import UserModel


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
        users = UserModel()
        providers = ProviderModel()
        if users.get_by_email("admin@lsf.com"):
            print("Demo data already exists - nothing to add.")
            return
        admin_id = users.create("Site Admin", "admin@lsf.com", "9800000000", pw, "admin")
        users.create("Nita User", "user@lsf.com", "9800000001", pw, "user")
        demo = [("Ram Thapa", "ram@lsf.com", "Plumber", 6, "Kathmandu", "pending", (70, 130, 180)),
                ("Sita Gurung", "sita@lsf.com", "Electrician", 4, "Lalitpur", "pending", (180, 110, 70)),
                ("Hari Karki", "hari@lsf.com", "Tutor", 8, "Bhaktapur", "approved", (90, 160, 100))]
        for i, (name, email, cat, exp, loc, status, colour) in enumerate(demo, start=1):
            uid = users.create(name, email, "98000001%02d" % i, pw, "provider")
            pid = providers.create(uid, cat, exp, loc, "98000001%02d" % i)
            for kind in ("id", "certificate"):
                stored = f"demo_{pid}_{kind}.png"
                tiny_png(os.path.join(app.config["UPLOAD_FOLDER"], stored), colour)
                providers.add_document(pid, kind, f"{name.split()[0]}_{kind}.png", stored)
            if status == "approved":
                providers.set_verification(pid, "approved", admin_id)
        users.db.commit()
        print("Demo data added. Log in with admin@lsf.com / Password@123")


if __name__ == "__main__":
    application = create_app()
    print("Seeding MySQL database")
    seed(application)
