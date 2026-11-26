"""
database.py - Data layer for the Event Ticketing Platform.
All SQL lives here. The UI (ui.py) only calls the functions below.

Tables: users, events, ticket_types, bookings
"""
import sqlite3, hashlib, os, secrets, datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tickets.db")
db = sqlite3.connect(DB_PATH, isolation_level=None)  # manual transactions
db.row_factory = sqlite3.Row


class BookingError(Exception):
    """Raised when a booking, refund or similar action isn't allowed."""


class EmailTaken(Exception):
    """Raised when registering with an email that already exists."""


# ---------- Security ----------
def hash_pw(pw, salt=None):
    salt = salt or os.urandom(8).hex()
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 60000).hex()
    return f"{salt}${h}"


def check_pw(pw, stored):
    return hash_pw(pw, stored.split("$")[0]) == stored


# ---------- Schema + seed ----------
def init_db():
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE,
        password TEXT, role TEXT CHECK(role IN ('Attendee','Organizer','Admin')));
    CREATE TABLE IF NOT EXISTS events(
        id INTEGER PRIMARY KEY, title TEXT, category TEXT, venue TEXT, date TEXT,
        description TEXT, organizer_id INTEGER REFERENCES users(id),
        status TEXT DEFAULT 'Pending');
    CREATE TABLE IF NOT EXISTS ticket_types(
        id INTEGER PRIMARY KEY, event_id INTEGER REFERENCES events(id),
        name TEXT, price REAL, capacity INTEGER, sold INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS bookings(
        id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id),
        ticket_type_id INTEGER REFERENCES ticket_types(id), qty INTEGER, total REAL,
        status TEXT DEFAULT 'Paid', code TEXT UNIQUE, checked_in INTEGER DEFAULT 0,
        created TEXT);
    """)
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        return
    for n, e, p, r in [("Admin", "admin@demo.com", "admin123", "Admin"),
                       ("Nile Events Co.", "org@demo.com", "org123", "Organizer"),
                       ("Sara Ahmed", "user@demo.com", "user123", "Attendee")]:
        db.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                   (n, e, hash_pw(p), r))
    seed = [("Cairo Jazz Night", "Music", "Opera House, Cairo", "2026-12-18",
             "An evening of live jazz under the lights.", "Approved",
             [("Regular", 250, 120), ("VIP", 600, 30)]),
            ("DevFest Egypt", "Tech", "AUC New Cairo", "2027-01-09",
             "Talks, workshops and a hiring fair for developers.", "Approved",
             [("Student", 100, 200), ("Standard", 300, 150)]),
            ("Alexandria Marathon", "Sports", "Corniche, Alexandria", "2027-02-06",
             "10K and 21K road race along the sea.", "Approved",
             [("10K", 150, 500), ("21K", 250, 300)]),
            ("Modern Art Expo", "Arts", "Zamalek Gallery", "2027-01-22",
             "Contemporary Egyptian artists, one weekend.", "Pending",
             [("Entry", 80, 100)])]
    for t, c, v, d, desc, st, tiers in seed:
        cur = db.execute("INSERT INTO events(title,category,venue,date,description,"
                         "organizer_id,status) VALUES(?,?,?,?,?,2,?)", (t, c, v, d, desc, st))
        for n, p, cap in tiers:
            db.execute("INSERT INTO ticket_types(event_id,name,price,capacity) VALUES(?,?,?,?)",
                       (cur.lastrowid, n, p, cap))


# ---------- Users ----------
def get_user_by_email(email):
    return db.execute("SELECT * FROM users WHERE email=?", (email.strip().lower(),)).fetchone()


def create_user(name, email, password, role):
    try:
        db.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                   (name, email.strip().lower(), hash_pw(password), role))
    except sqlite3.IntegrityError:
        raise EmailTaken(email)


def list_users():
    return db.execute("SELECT id,name,email,role FROM users").fetchall()


def count_users():
    return db.execute("SELECT COUNT(*) FROM users").fetchone()[0]


# ---------- Events ----------
def search_events(text="", category=None):
    """Approved events with starting price and tickets left."""
    sql = ("SELECT e.*, MIN(t.price) minp, SUM(t.capacity-t.sold) remaining FROM events e "
           "JOIN ticket_types t ON t.event_id=e.id WHERE e.status='Approved' AND e.title LIKE ?")
    args = [f"%{text.strip()}%"]
    if category:
        sql += " AND e.category=?"
        args.append(category)
    return db.execute(sql + " GROUP BY e.id ORDER BY e.date", args).fetchall()


def get_ticket_types(event_id):
    return db.execute("SELECT * FROM ticket_types WHERE event_id=?", (event_id,)).fetchall()


def create_event(title, category, venue, date, description, organizer_id, tiers):
    """tiers = [(name, price, capacity), ...]. New events start as Pending."""
    cur = db.execute("INSERT INTO events(title,category,venue,date,description,organizer_id,status)"
                     " VALUES(?,?,?,?,?,?,'Pending')",
                     (title, category, venue, date, description, organizer_id))
    for nm, pr, cp in tiers:
        db.execute("INSERT INTO ticket_types(event_id,name,price,capacity) VALUES(?,?,?,?)",
                   (cur.lastrowid, nm, pr, cp))
    return cur.lastrowid


def event_stats(organizer_id=None):
    sql = """SELECT e.id, e.title, e.date, e.status,
             COALESCE((SELECT SUM(sold) FROM ticket_types WHERE event_id=e.id),0) sold,
             COALESCE((SELECT SUM(capacity) FROM ticket_types WHERE event_id=e.id),0) cap,
             COALESCE((SELECT SUM(b.total) FROM bookings b JOIN ticket_types t ON t.id=b.ticket_type_id
                       WHERE t.event_id=e.id AND b.status='Paid'),0) rev FROM events e"""
    if organizer_id:
        return db.execute(sql + " WHERE e.organizer_id=? ORDER BY e.date", (organizer_id,)).fetchall()
    return db.execute(sql + " ORDER BY e.date").fetchall()


def pending_events():
    return db.execute("""SELECT e.*, u.name oname FROM events e JOIN users u ON u.id=e.organizer_id
                         WHERE e.status='Pending'""").fetchall()


def set_event_status(event_id, status):
    db.execute("UPDATE events SET status=? WHERE id=?", (status, event_id))


# ---------- Bookings ----------
def book_tickets(user_id, ticket_type_id, qty):
    """Reserve and pay for tickets atomically. Returns the booking code.
    BEGIN IMMEDIATE locks the database so two buyers can't take the last ticket."""
    if not 1 <= qty <= 10:
        raise BookingError("Choose between 1 and 10 tickets.")
    db.execute("BEGIN IMMEDIATE")
    try:
        t = db.execute("SELECT * FROM ticket_types WHERE id=?", (ticket_type_id,)).fetchone()
        left = t["capacity"] - t["sold"]
        if left < qty:
            raise BookingError(f"Only {left} left for {t['name']}.")
        code = secrets.token_hex(4).upper()
        db.execute("UPDATE ticket_types SET sold=sold+? WHERE id=?", (qty, t["id"]))
        db.execute("INSERT INTO bookings(user_id,ticket_type_id,qty,total,status,code,created)"
                   " VALUES(?,?,?,?,'Paid',?,?)",
                   (user_id, t["id"], qty, qty * t["price"], code,
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))
        db.execute("COMMIT")
        return code
    except Exception:
        db.execute("ROLLBACK")
        raise


def user_bookings(user_id):
    return db.execute("""SELECT b.*, e.title, t.name tname FROM bookings b
        JOIN ticket_types t ON t.id=b.ticket_type_id JOIN events e ON e.id=t.event_id
        WHERE b.user_id=? ORDER BY b.id DESC""", (user_id,)).fetchall()


def get_ticket(code):
    return db.execute("""SELECT b.*, e.title, e.date, e.venue, e.organizer_id, t.name tname
        FROM bookings b JOIN ticket_types t ON t.id=b.ticket_type_id
        JOIN events e ON e.id=t.event_id WHERE b.code=?""", (code,)).fetchone()


def cancel_booking(code):
    """Refund an unused, paid booking and put its tickets back on sale."""
    db.execute("BEGIN IMMEDIATE")
    try:
        b = db.execute("SELECT * FROM bookings WHERE code=?", (code,)).fetchone()
        if not b or b["status"] != "Paid" or b["checked_in"]:
            raise BookingError("Only unused, paid bookings can be refunded.")
        db.execute("UPDATE bookings SET status='Refunded' WHERE id=?", (b["id"],))
        db.execute("UPDATE ticket_types SET sold=sold-? WHERE id=?", (b["qty"], b["ticket_type_id"]))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise


def check_in(code, user_id, role):
    """Gate scan. Returns (result, ticket) where result is
    'invalid' | 'refunded' | 'used' | 'ok'. Organizers can only scan their own events."""
    t = get_ticket(code.strip().upper())
    if not t or (role == "Organizer" and t["organizer_id"] != user_id):
        return "invalid", None
    if t["status"] != "Paid":
        return "refunded", t
    if t["checked_in"]:
        return "used", t
    db.execute("UPDATE bookings SET checked_in=1 WHERE id=?", (t["id"],))
    return "ok", t


