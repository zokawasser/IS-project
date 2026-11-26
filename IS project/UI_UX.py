"""
ui.py - Tkinter interface for the Event Ticketing Platform (UI/UX only).
All data access goes through database.py.

Run:  python ui.py
Demo accounts:
    admin@demo.com / admin123      (Admin)
    org@demo.com   / org123        (Organizer)
    user@demo.com  / user123       (Attendee)
"""
import tkinter as tk
from tkinter import ttk, messagebox
import hashlib, datetime

import Database as dbm

# ---------- Design tokens ----------
INK, GOLD, PAPER, CARD = "#14213D", "#F5A623", "#F4F5F9", "#FFFFFF"
TEXT, MUTED, OK, BAD, LINE = "#1B2333", "#6B7689", "#1E9E6A", "#C8433B", "#DDE1EA"
FONT = "Segoe UI"
CAT_COLORS = {"Music": "#5B4B8A", "Tech": "#1F6F8B", "Sports": "#2E8B57",
              "Arts": "#B5546B", "Business": "#4A5568", "Other": "#7A6A4F"}


def money(x):
    return f"EGP {x:,.0f}"


# ---------- Small UI helpers ----------
class ScrollFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PAPER)
        self.c = tk.Canvas(self, bg=PAPER, highlightthickness=0)
        sb = ttk.Scrollbar(self, command=self.c.yview)
        self.inner = tk.Frame(self.c, bg=PAPER)
        self.inner.bind("<Configure>", lambda e: self.c.configure(scrollregion=self.c.bbox("all")))
        self.win = self.c.create_window((0, 0), window=self.inner, anchor="nw")
        self.c.bind("<Configure>", lambda e: self.c.itemconfig(self.win, width=e.width))
        self.c.configure(yscrollcommand=sb.set)
        self.c.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.c.bind("<Enter>", lambda e: self.c.bind_all("<MouseWheel>", self._wheel))
        self.c.bind("<Leave>", lambda e: self.c.unbind_all("<MouseWheel>"))

    def _wheel(self, e):
        self.c.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")


def button(parent, text, cmd, kind="primary", **kw):
    colors = {"primary": (INK, "white"), "gold": (GOLD, INK),
              "ghost": (CARD, INK), "danger": (BAD, "white")}
    bg, fg = colors[kind]
    return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, activebackground=bg,
                     activeforeground=fg, relief="flat", bd=0, padx=16, pady=8,
                     font=(FONT, 10, "bold"), cursor="hand2", **kw)


def label(parent, text, size=10, bold=False, color=TEXT, bg=None, **kw):
    return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"),
                    fg=color, bg=bg or parent["bg"], **kw)


def entry(parent, show=None, width=30):
    return tk.Entry(parent, show=show, width=width, font=(FONT, 11), relief="flat",
                    highlightthickness=1, highlightbackground=LINE, highlightcolor=INK, bg="white")


def tree(parent, cols, widths, height=12):
    t = ttk.Treeview(parent, columns=cols, show="headings", height=height)
    for c, w in zip(cols, widths):
        t.heading(c, text=c)
        t.column(c, width=w, anchor="w")
    return t


def modal(app, title, w=460, h=520):
    win = tk.Toplevel(app, bg=CARD)
    win.title(title)
    win.geometry(f"{w}x{h}")
    win.transient(app)
    win.grab_set()
    return win


# ---------- Application ----------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TicketNile - Event Ticketing")
        self.geometry("1120x700")
        self.minsize(960, 600)
        self.configure(bg=PAPER)
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Treeview", rowheight=30, font=(FONT, 10), background=CARD,
                     fieldbackground=CARD, bordercolor=LINE)
        st.configure("Treeview.Heading", font=(FONT, 10, "bold"), background=PAPER, foreground=INK)
        st.map("Treeview", background=[("selected", INK)], foreground=[("selected", "white")])
        self.user = None
        self.login_screen()

    def clear(self):
        for w in self.winfo_children():
            w.destroy()

    # ----- Auth -----
    def login_screen(self):
        self.clear()
        self.user = None
        wrap = tk.Frame(self, bg=INK)
        wrap.pack(fill="both", expand=True)
        left = tk.Frame(wrap, bg=INK)
        left.pack(side="left", fill="both", expand=True, padx=60)
        tk.Label(left, text="TicketNile", font=(FONT, 40, "bold"), fg=GOLD, bg=INK).pack(
            anchor="w", pady=(170, 6))
        tk.Label(left, text="Find an event. Book your seat.\nWalk in with a code.",
                 font=(FONT, 16), fg="white", bg=INK, justify="left").pack(anchor="w")
        card = tk.Frame(wrap, bg=CARD, padx=40, pady=40)
        card.pack(side="right", fill="y")
        label(card, "Sign in", 20, True).pack(anchor="w", pady=(60, 18))
        label(card, "Email").pack(anchor="w")
        self.e_mail = entry(card)
        self.e_mail.pack(fill="x", ipady=6, pady=(2, 12))
        label(card, "Password").pack(anchor="w")
        self.e_pw = entry(card, show="•")
        self.e_pw.pack(fill="x", ipady=6, pady=(2, 18))
        self.e_pw.bind("<Return>", lambda e: self.do_login())
        button(card, "Sign in", self.do_login, "gold").pack(fill="x")
        button(card, "Create an account", self.register_dialog, "ghost").pack(fill="x", pady=8)
        label(card, "Demo: user@demo.com / user123\norg@demo.com / org123\n"
                    "admin@demo.com / admin123", 9, color=MUTED, justify="left").pack(
            anchor="w", pady=20)

    def do_login(self):
        r = dbm.get_user_by_email(self.e_mail.get())
        if not r or not dbm.check_pw(self.e_pw.get(), r["password"]):
            return messagebox.showerror("Can't sign in", "Email or password is incorrect.")
        self.user = r
        self.main_screen()

    def register_dialog(self):
        win = modal(self, "Create an account", 400, 470)
        f = tk.Frame(win, bg=CARD, padx=30, pady=24)
        f.pack(fill="both", expand=True)
        fields = {}
        for k in ("Full name", "Email", "Password"):
            label(f, k).pack(anchor="w")
            fields[k] = entry(f, show="•" if k == "Password" else None)
            fields[k].pack(fill="x", ipady=5, pady=(2, 10))
        label(f, "I want to").pack(anchor="w")
        role = ttk.Combobox(f, values=["Attend events", "Organize events"], state="readonly")
        role.current(0)
        role.pack(fill="x", pady=(2, 18))

        def save():
            n, e, p = (fields[k].get().strip() for k in ("Full name", "Email", "Password"))
            if not n or "@" not in e or len(p) < 6:
                return messagebox.showerror("Check your details",
                                            "Enter your name, a valid email and a password of 6+ characters.")
            try:
                dbm.create_user(n, e, p, "Organizer" if role.current() else "Attendee")
            except dbm.EmailTaken:
                return messagebox.showerror("Email already used", "Try signing in instead.")
            win.destroy()
            messagebox.showinfo("Account created", "You can sign in now.")
        button(f, "Create account", save, "gold").pack(fill="x")

    # ----- Shell -----
    def main_screen(self):
        self.clear()
        side = tk.Frame(self, bg=INK, width=220)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="TicketNile", font=(FONT, 18, "bold"), fg=GOLD, bg=INK).pack(
            anchor="w", padx=20, pady=(24, 2))
        tk.Label(side, text=f"{self.user['name']}\n{self.user['role']}", font=(FONT, 9),
                 fg="#A9B4CC", bg=INK, justify="left").pack(anchor="w", padx=20, pady=(0, 24))
        role = self.user["role"]
        nav = {"Attendee": [("Browse events", self.v_browse), ("My tickets", self.v_tickets)],
               "Organizer": [("Dashboard", self.v_dashboard), ("My events", self.v_myevents),
                             ("Check-in", self.v_checkin)],
               "Admin": [("Dashboard", self.v_dashboard), ("Approvals", self.v_approvals),
                         ("Users", self.v_users), ("Check-in", self.v_checkin)]}[role]
        self.nav_btns = {}
        for text, fn in nav:
            b = tk.Button(side, text=text, anchor="w", relief="flat", bd=0, padx=20, pady=10,
                          bg=INK, fg="white", activebackground="#22335C", activeforeground="white",
                          font=(FONT, 11), cursor="hand2",
                          command=lambda t=text, f=fn: self.go(t, f))
            b.pack(fill="x")
            self.nav_btns[text] = b
        tk.Button(side, text="Sign out", anchor="w", relief="flat", bd=0, padx=20, pady=10,
                  bg=INK, fg="#A9B4CC", font=(FONT, 10), cursor="hand2",
                  command=self.login_screen).pack(side="bottom", fill="x", pady=16)
        self.content = tk.Frame(self, bg=PAPER)
        self.content.pack(side="left", fill="both", expand=True)
        self.go(nav[0][0], nav[0][1])

    def go(self, name, fn):
        for n, b in self.nav_btns.items():
            b.configure(bg="#22335C" if n == name else INK)
        for w in self.content.winfo_children():
            w.destroy()
        fn()

    def header(self, title, sub=None):
        h = tk.Frame(self.content, bg=PAPER)
        h.pack(fill="x", padx=32, pady=(26, 10))
        label(h, title, 22, True).pack(anchor="w")
        if sub:
            label(h, sub, 10, color=MUTED).pack(anchor="w")
        return h

    # ----- Attendee: browse -----
    def v_browse(self):
        h = self.header("Browse events", "Pick an event, choose a ticket type, pay, and get your code.")
        bar = tk.Frame(h, bg=PAPER)
        bar.pack(anchor="w", pady=10)
        self.q = entry(bar, width=28)
        self.q.pack(side="left", ipady=5)
        self.cat = ttk.Combobox(bar, values=["All categories"] + list(CAT_COLORS), state="readonly", width=16)
        self.cat.current(0)
        self.cat.pack(side="left", padx=10)
        button(bar, "Search", self.render_cards, "primary").pack(side="left")
        self.q.bind("<Return>", lambda e: self.render_cards())
        self.cards = ScrollFrame(self.content)
        self.cards.pack(fill="both", expand=True, padx=32, pady=(0, 16))
        self.render_cards()

    def render_cards(self):
        for w in self.cards.inner.winfo_children():
            w.destroy()
        rows = dbm.search_events(self.q.get(), self.cat.get() if self.cat.current() > 0 else None)
        if not rows:
            return label(self.cards.inner, "No events match your search. Try another keyword or category.",
                         11, color=MUTED).pack(pady=40)
        for i, r in enumerate(rows):
            c = tk.Frame(self.cards.inner, bg=CARD, highlightthickness=1, highlightbackground=LINE)
            c.grid(row=i // 3, column=i % 3, padx=8, pady=8, sticky="nsew")
            self.cards.inner.grid_columnconfigure(i % 3, weight=1, uniform="c")
            strip = tk.Frame(c, bg=CAT_COLORS.get(r["category"], "#777"), height=70)
            strip.pack(fill="x")
            tk.Label(strip, text=r["category"], fg="white", bg=strip["bg"],
                     font=(FONT, 10, "bold")).place(x=12, y=22)
            body = tk.Frame(c, bg=CARD, padx=14, pady=12)
            body.pack(fill="both", expand=True)
            label(body, r["title"], 13, True, wraplength=250, justify="left").pack(anchor="w")
            label(body, f"{r['date']}  |  {r['venue']}", 9, color=MUTED, wraplength=250,
                  justify="left").pack(anchor="w", pady=(4, 8))
            sold_out = r["remaining"] <= 0
            label(body, "Sold out" if sold_out else f"From {money(r['minp'])}  -  {r['left']} left",
                  10, True, BAD if sold_out else OK).pack(anchor="w", pady=(0, 10))
            if not sold_out:
                button(body, "Book tickets", lambda ev=r: self.book_dialog(ev), "gold").pack(anchor="w")

    def book_dialog(self, ev):
        types = dbm.get_ticket_types(ev["id"])
        win = modal(self, f"Book - {ev['title']}", 440, 560)
        f = tk.Frame(win, bg=CARD, padx=28, pady=22)
        f.pack(fill="both", expand=True)
        label(f, ev["title"], 16, True, wraplength=380, justify="left").pack(anchor="w")
        label(f, f"{ev['date']}  |  {ev['venue']}", 9, color=MUTED).pack(anchor="w", pady=(2, 6))
        label(f, ev["description"] or "", 10, wraplength=380, justify="left").pack(anchor="w", pady=(0, 14))
        label(f, "Ticket type").pack(anchor="w")
        opts = [f"{t['name']}  -  {money(t['price'])}  ({t['capacity'] - t['sold']} left)" for t in types]
        cb = ttk.Combobox(f, values=opts, state="readonly")
        cb.current(0)
        cb.pack(fill="x", pady=(2, 10))
        label(f, "Quantity (max 10)").pack(anchor="w")
        qty = tk.Spinbox(f, from_=1, to=10, width=6, font=(FONT, 11))
        qty.pack(anchor="w", pady=(2, 10))
        label(f, "Card number (demo - nothing is charged)").pack(anchor="w")
        card = entry(f)
        card.pack(fill="x", ipady=5, pady=(2, 10))
        total = label(f, "", 14, True)
        total.pack(anchor="w", pady=6)

        def upd(*_):
            try:
                total.config(text=f"Total: {money(types[cb.current()]['price'] * int(qty.get()))}")
            except ValueError:
                total.config(text="Total: -")
        cb.bind("<<ComboboxSelected>>", upd)
        qty.config(command=upd)
        qty.bind("<KeyRelease>", upd)
        upd()

        def pay():
            try:
                n = int(qty.get())
            except ValueError:
                return messagebox.showerror("Quantity", "Choose between 1 and 10 tickets.")
            digits = card.get().replace(" ", "")
            if len(digits) != 16 or not digits.isdigit():
                return messagebox.showerror("Card number", "Enter a 16-digit card number.")
            try:
                code = dbm.book_tickets(self.user["id"], types[cb.current()]["id"], n)
            except dbm.BookingError as ex:
                return messagebox.showerror("Can't complete booking", str(ex))
            win.destroy()
            self.render_cards()
            self.show_ticket(code)
        button(f, "Pay and get tickets", pay, "gold").pack(fill="x", pady=(10, 0))

    # ----- Attendee: tickets -----
    def v_tickets(self):
        self.header("My tickets", "Show the code at the gate. Select a booking to open its ticket.")
        f = tk.Frame(self.content, bg=PAPER)
        f.pack(fill="both", expand=True, padx=32)
        self.tt = tree(f, ("Code", "Event", "Type", "Qty", "Total", "Status", "Booked"),
                       (90, 230, 90, 50, 100, 90, 130))
        self.tt.pack(fill="both", expand=True)
        for r in dbm.user_bookings(self.user["id"]):
            st = "Used" if r["checked_in"] else r["status"]
            self.tt.insert("", "end", iid=r["code"], values=(r["code"], r["title"], r["tname"],
                                                           r["qty"], money(r["total"]), st, r["created"]))
        bar = tk.Frame(self.content, bg=PAPER)
        bar.pack(fill="x", padx=32, pady=14)
        button(bar, "Open ticket", self.open_selected, "gold").pack(side="left")
        button(bar, "Cancel and refund", self.cancel_selected, "danger").pack(side="left", padx=10)

    def selected_code(self):
        s = self.tt.selection()
        if not s:
            messagebox.showinfo("Select a booking", "Click a booking in the list first.")
        return s[0] if s else None

    def open_selected(self):
        code = self.selected_code()
        if code:
            self.show_ticket(code)

    def cancel_selected(self):
        code = self.selected_code()
        if not code or not messagebox.askyesno("Cancel booking",
                                               "Refund this booking? The tickets go back on sale."):
            return
        try:
            dbm.cancel_booking(code)
        except dbm.BookingError as ex:
            return messagebox.showerror("Can't cancel", str(ex))
        self.go("My tickets", self.v_tickets)

    def show_ticket(self, code):
        r = dbm.get_ticket(code)
        win = modal(self, "Your ticket", 640, 300)
        win.configure(bg=PAPER)
        t = tk.Frame(win, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        t.pack(fill="both", expand=True, padx=20, pady=20)
        main = tk.Frame(t, bg=CARD, padx=22, pady=18)
        main.pack(side="left", fill="both", expand=True)
        label(main, r["title"], 17, True, wraplength=300, justify="left").pack(anchor="w")
        label(main, f"{r['date']}  |  {r['venue']}", 10, color=MUTED).pack(anchor="w", pady=(4, 14))
        label(main, f"{r['qty']} x {r['tname']}", 12, True).pack(anchor="w")
        label(main, f"Paid {money(r['total'])}", 10, color=OK).pack(anchor="w")
        label(main, f"Code  {r['code']}", 14, True, color=INK).pack(anchor="w", pady=(16, 0))
        sep = tk.Canvas(t, width=2, bg=CARD, highlightthickness=0)  # perforation line
        sep.pack(side="left", fill="y", pady=8)
        sep.create_line(1, 0, 1, 600, dash=(4, 4), fill=MUTED)
        stub = tk.Frame(t, bg=CARD, padx=18, pady=18)
        stub.pack(side="left")
        self.draw_qr(stub, r["code"])
        label(stub, "Scan at the gate", 9, color=MUTED).pack(pady=(6, 0))

    def draw_qr(self, parent, code, n=25, s=6):
        """Decorative QR-style code derived from the ticket code (swap in the `qrcode` lib for a real QR)."""
        cv = tk.Canvas(parent, width=n * s, height=n * s, bg="white", highlightthickness=0)
        cv.pack()
        bits = bin(int(hashlib.sha256(code.encode()).hexdigest(), 16))[2:].zfill(256)
        for y in range(n):
            for x in range(n):
                corner = [(ox, oy) for ox, oy in ((0, 0), (n - 7, 0), (0, n - 7))
                          if ox <= x < ox + 7 and oy <= y < oy + 7]
                if corner:
                    d = max(abs(x - corner[0][0] - 3), abs(y - corner[0][1] - 3))
                    on = d != 2  # 7x7 finder: dark ring, light ring, dark centre
                else:
                    on = bits[(y * n + x) % 256] == "1"
                if on:
                    cv.create_rectangle(x * s, y * s, x * s + s, y * s + s, fill=INK, outline=INK)

    # ----- Organizer: my events -----
    def v_myevents(self):
        h = self.header("My events", "New events go to the admin for approval before they appear to attendees.")
        button(h, "Create event", self.create_event_dialog, "gold").pack(anchor="w", pady=8)
        f = tk.Frame(self.content, bg=PAPER)
        f.pack(fill="both", expand=True, padx=32, pady=(0, 20))
        t = tree(f, ("Event", "Date", "Status", "Sold / Capacity", "Revenue"), (260, 100, 100, 130, 120))
        t.pack(fill="both", expand=True)
        for r in dbm.event_stats(self.user["id"]):
            t.insert("", "end", values=(r["title"], r["date"], r["status"],
                                        f"{r['sold']} / {r['cap']}", money(r["rev"])))

    def create_event_dialog(self):
        win = modal(self, "Create event", 500, 640)
        f = tk.Frame(win, bg=CARD, padx=28, pady=20)
        f.pack(fill="both", expand=True)
        e = {}
        for k in ("Title", "Venue", "Date (YYYY-MM-DD)"):
            label(f, k).pack(anchor="w")
            e[k] = entry(f, width=50)
            e[k].pack(fill="x", ipady=4, pady=(2, 8))
        label(f, "Category").pack(anchor="w")
        cat = ttk.Combobox(f, values=list(CAT_COLORS), state="readonly")
        cat.current(0)
        cat.pack(fill="x", pady=(2, 8))
        label(f, "Description").pack(anchor="w")
        desc = tk.Text(f, height=3, font=(FONT, 10), relief="flat", highlightthickness=1,
                       highlightbackground=LINE)
        desc.pack(fill="x", pady=(2, 10))
        label(f, "Ticket types (leave a row empty to skip)", 10, True).pack(anchor="w")
        rows = []
        for nm, pr, cp in (("Regular", "200", "100"), ("VIP", "500", "20"), ("", "", "")):
            r = tk.Frame(f, bg=CARD)
            r.pack(fill="x", pady=3)
            a, b, c = entry(r, width=14), entry(r, width=8), entry(r, width=8)
            for w, v in ((a, nm), (b, pr), (c, cp)):
                w.insert(0, v)
                w.pack(side="left", padx=(0, 8), ipady=3)
            rows.append((a, b, c))
        label(f, "Name  |  Price (EGP)  |  Capacity", 9, color=MUTED).pack(anchor="w")

        def save():
            title, venue, date = (e[k].get().strip() for k in ("Title", "Venue", "Date (YYYY-MM-DD)"))
            try:
                datetime.datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                return messagebox.showerror("Date", "Use the format YYYY-MM-DD, for example 2027-03-15.")
            tiers = []
            for a, b, c in rows:
                if a.get().strip():
                    try:
                        tiers.append((a.get().strip(), float(b.get()), int(c.get())))
                    except ValueError:
                        return messagebox.showerror("Ticket types", "Price and capacity must be numbers.")
            if not title or not venue or not tiers:
                return messagebox.showerror("Missing details", "Add a title, venue and at least one ticket type.")
            dbm.create_event(title, cat.get(), venue, date, desc.get("1.0", "end").strip(),
                             self.user["id"], tiers)
            win.destroy()
            self.go("My events", self.v_myevents)
        button(f, "Submit for approval", save, "gold").pack(fill="x", pady=12)

    # ----- Dashboard (organizer + admin) -----
    def v_dashboard(self):
        admin = self.user["role"] == "Admin"
        self.header("Dashboard", "Sales across all events" if admin else "Sales across your events")
        stats = dbm.event_stats(None if admin else self.user["id"])
        row = tk.Frame(self.content, bg=PAPER)
        row.pack(fill="x", padx=32, pady=6)
        kpis = [("Revenue", money(sum(s["rev"] for s in stats))),
                ("Tickets sold", str(sum(s["sold"] for s in stats))),
                ("Events", str(len(stats)))]
        if admin:
            kpis.append(("Users", str(dbm.count_users())))
        for i, (k, v) in enumerate(kpis):
            c = tk.Frame(row, bg=CARD, padx=18, pady=14, highlightthickness=1, highlightbackground=LINE)
            c.grid(row=0, column=i, padx=(0, 12), sticky="w")
            label(c, k, 10, color=MUTED).pack(anchor="w")
            label(c, v, 20, True, INK).pack(anchor="w")
        label(self.content, "Revenue by event", 13, True).pack(anchor="w", padx=32, pady=(22, 6))
        cv = tk.Canvas(self.content, bg=CARD, height=300, highlightthickness=1, highlightbackground=LINE)
        cv.pack(fill="x", padx=32)
        cv.bind("<Configure>", lambda e: self.draw_bars(cv, stats))

    def draw_bars(self, cv, stats):
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if not stats or max(s["rev"] for s in stats) == 0:
            return cv.create_text(w / 2, h / 2, text="No sales yet. Bookings will appear here.",
                                  fill=MUTED, font=(FONT, 11))
        top = max(s["rev"] for s in stats)
        slot = (w - 60) / len(stats)
        for i, s in enumerate(stats):
            bh = (h - 70) * s["rev"] / top
            x0 = 40 + i * slot + slot * 0.2
            x1 = 40 + (i + 1) * slot - slot * 0.2
            cv.create_rectangle(x0, h - 40 - bh, x1, h - 40, fill=GOLD if i % 2 else INK, outline="")
            cv.create_text((x0 + x1) / 2, h - 50 - bh, text=money(s["rev"]), font=(FONT, 9, "bold"), fill=TEXT)
            cv.create_text((x0 + x1) / 2, h - 22, text=s["title"][:18], font=(FONT, 9), fill=MUTED)

    # ----- Check-in -----
    def v_checkin(self):
        self.header("Gate check-in", "Type or scan the ticket code to let someone in.")
        f = tk.Frame(self.content, bg=PAPER)
        f.pack(anchor="w", padx=32, pady=10)
        code = entry(f, width=20)
        code.pack(side="left", ipady=8)
        res = label(self.content, "", 18, True)
        res.pack(anchor="w", padx=32, pady=24)
        detail = label(self.content, "", 11, color=MUTED, justify="left")
        detail.pack(anchor="w", padx=32)

        def check(*_):
            status, t = dbm.check_in(code.get(), self.user["id"], self.user["role"])
            msgs = {"invalid": ("Invalid ticket", BAD, "No booking with this code for your events."),
                    "refunded": ("Ticket refunded", BAD, ""),
                    "used": ("Already used", BAD, "This code was already scanned."),
                    "ok": ("Welcome in", OK, "")}
            title, color, note = msgs[status]
            res.config(text=title, fg=color)
            info = f"{t['title']}\n{t['qty']} x {t['tname']}" if t else ""
            detail.config(text=(info + "\n" + note).strip())
        code.bind("<Return>", check)
        button(f, "Check ticket", check, "gold").pack(side="left", padx=10)

    # ----- Admin -----
    def v_approvals(self):
        self.header("Approvals", "Review events before they go on sale.")
        f = tk.Frame(self.content, bg=PAPER)
        f.pack(fill="both", expand=True, padx=32)
        t = tree(f, ("ID", "Event", "Category", "Date", "Organizer"), (50, 260, 100, 100, 180))
        t.pack(fill="both", expand=True)
        for r in dbm.pending_events():
            t.insert("", "end", iid=r["id"], values=(r["id"], r["title"], r["category"], r["date"], r["oname"]))
        if not t.get_children():
            label(f, "Nothing waiting for review.", 11, color=MUTED).pack(pady=20)

        def act(status):
            s = t.selection()
            if not s:
                return messagebox.showinfo("Select an event", "Click an event in the list first.")
            dbm.set_event_status(s[0], status)
            self.go("Approvals", self.v_approvals)
        bar = tk.Frame(self.content, bg=PAPER)
        bar.pack(fill="x", padx=32, pady=14)
        button(bar, "Approve", lambda: act("Approved"), "gold").pack(side="left")
        button(bar, "Reject", lambda: act("Rejected"), "danger").pack(side="left", padx=10)

    def v_users(self):
        self.header("Users")
        f = tk.Frame(self.content, bg=PAPER)
        f.pack(fill="both", expand=True, padx=32, pady=(0, 20))
        t = tree(f, ("ID", "Name", "Email", "Role"), (50, 220, 260, 110))
        t.pack(fill="both", expand=True)
        for r in dbm.list_users():
            t.insert("", "end", values=tuple(r))


if __name__ == "__main__":
    dbm.init_db()
    App().mainloop()
