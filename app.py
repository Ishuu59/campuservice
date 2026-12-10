import csv, io, os, uuid
from functools import wraps
from flask import Flask, render_template as view, request, redirect, url_for, flash, abort, jsonify, Response
from flask_login import LoginManager, login_user, logout_user, login_required, current_user as me
from flask_wtf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config
from models import *

CATS = ["Classroom", "Laboratory", "Electrical", "Plumbing", "Cleaning", "Internet/IT"]
PRIORITIES = ["Low", "Medium", "High", "Urgent"]
app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
db.init_app(app); CSRFProtect(app)
lm = LoginManager(app); lm.login_view = "login"
lm.user_loader(lambda i: db.session.get(User, int(i)))

def role(*roles):
    def deco(f):
        @wraps(f)
        @login_required
        def inner(*a, **k):
            if me.role not in roles: abort(403)
            return f(*a, **k)
        return inner
    return deco

@app.context_processor
def inject():
    n = Notification.query.filter_by(user_id=me.id, read=False).count() if me.is_authenticated else 0
    return dict(unread=n, CATS=CATS, PRIORITIES=PRIORITIES)

def field(name, limit=500): return request.form.get(name, "").strip()[:limit]
def notify(uid, r, text):
    if uid: db.session.add(Notification(user_id=uid, request_id=r.id, text=f"{r.code}: {text}"))
def log(r, new, remark=""):
    db.session.add(RequestLog(request_id=r.id, actor_id=me.id, old=r.status, new=new, remark=remark))
    r.status = new
def save_image(name):
    f = request.files.get(name)
    if not f or not f.filename: return None
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"): abort(400, "Only JPG, PNG or WEBP images are allowed.")
    new = uuid.uuid4().hex + ext
    f.save(os.path.join(app.config["UPLOAD_FOLDER"], new))
    return new
def back(r): return redirect(url_for("detail", rid=r.id))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = User.query.filter_by(email=field("email").lower()).first()
        if u and check_password_hash(u.password, request.form.get("password", "")):
            login_user(u); return redirect(url_for("home"))
        flash("Email or password is incorrect.")
    return view("login.html")

@app.post("/register")
def register():
    name, email, pw = field("name", 80), field("email", 120).lower(), request.form.get("password", "")
    if not name or "@" not in email or len(pw) < 8: flash("Enter a name, a valid email and 8+ character password.")
    elif User.query.filter_by(email=email).first(): flash("That email is already registered.")
    else:
        u = User(name=name, email=email, password=generate_password_hash(pw))
        db.session.add(u); db.session.commit(); login_user(u)
    return redirect(url_for("home"))

@app.post("/logout")
def logout():
    logout_user(); return redirect(url_for("login"))

@app.route("/")
@login_required
def home():
    q = ServiceRequest.query
    if me.role == "user":
        q = q.filter(db.or_(ServiceRequest.user_id == me.id, ServiceRequest.upvotes.any(user_id=me.id)))
    elif me.role == "staff":
        q = q.filter(db.or_(ServiceRequest.staff_id == me.id, ServiceRequest.category == me.department))
    everything = q.order_by(ServiceRequest.id.desc()).all()
    a, items = request.args, everything
    if a.get("status"): items = [r for r in items if r.status == a["status"]]
    if a.get("category"): items = [r for r in items if r.category == a["category"]]
    if a.get("overdue"): items = [r for r in items if r.overdue]
    s = a.get("q", "").lower()
    if s: items = [r for r in items if s in f"{r.code} {r.title} {r.building} {r.room}".lower()]
    if a.get("export") and me.role == "admin":
        out = io.StringIO(); w = csv.writer(out)
        w.writerow(["ID", "Title", "Category", "Location", "Priority", "Status", "Created (UTC)"])
        safe = lambda v: "'" + v if v.startswith(("=", "+", "-", "@")) else v
        for r in items:
            w.writerow([safe(str(v)) for v in (r.code, r.title, r.category, f"{r.building} {r.room}", r.priority, r.status, r.created_at)])
        return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=requests.csv"})
    stats = None
    if me.role == "admin":
        week = now() - timedelta(days=7)
        done = [r for r in everything if r.status == "Resolved"]
        hrs = sum((r.resolved_at - r.created_at).total_seconds() for r in done) / 3600 / len(done) if done else 0
        count = lambda s: sum(r.status == s for r in everything)
        stats = dict(kpi={"Total open": sum(r.is_open for r in everything), "In progress": count("In Progress"),
                          "Resolved this week": sum(r.resolved_at >= week for r in done), "Avg. resolution": f"{hrs:.1f} h"},
                     cats=[sum(r.category == c for r in everything) for c in CATS],
                     status=[count(s) for s in ("Submitted", "In Progress", "Resolved", "Rejected")])
    return view("home.html", items=items, stats=stats)

@app.route("/new", methods=["GET", "POST"])
@role("user")
def new():
    errors = {}
    if request.method == "POST":
        d = {k: field(k, n) for k, n in [("title", 120), ("description", 2000), ("building", 60), ("room", 30), ("category", 30), ("priority", 10)]}
        errors = {k: "This field is required." for k, v in d.items() if not v}
        if d["category"] not in CATS: errors["category"] = "Choose a category."
        if d["priority"] not in PRIORITIES: errors["priority"] = "Choose a priority."
        if not errors:
            r = ServiceRequest(**d, user_id=me.id, status="Submitted", image=save_image("image"))
            db.session.add(r); db.session.flush()
            r.code = f"CSR-{r.created_at.year}-{r.id:04d}"
            log(r, "Submitted", f"Routed to the {r.category} queue")
            for s in User.query.filter_by(role="staff", department=r.category): notify(s.id, r, "new request in your queue")
            db.session.commit(); flash(f"Request {r.code} submitted."); return back(r)
    return view("new.html", errors=errors)

@app.route("/api/duplicates")
@role("user")
def duplicates():
    c, b, room = (request.args.get(k, "").strip() for k in ("category", "building", "room"))
    if not (c and b and room): return jsonify([])
    rows = ServiceRequest.query.filter(ServiceRequest.category == c, db.func.lower(ServiceRequest.building) == b.lower(),
        db.func.lower(ServiceRequest.room) == room.lower(), ServiceRequest.status.in_(["Submitted", "In Progress"]))
    return jsonify([dict(id=r.id, code=r.code, title=r.title, votes=len(r.upvotes)) for r in rows])

@app.post("/request/<int:rid>/upvote")
@role("user")
def upvote(rid):
    r = db.get_or_404(ServiceRequest, rid)
    if r.is_open and r.user_id != me.id and not RequestUpvote.query.filter_by(request_id=rid, user_id=me.id).first():
        db.session.add(RequestUpvote(request_id=rid, user_id=me.id)); db.session.commit()
    flash(f"Your support for {r.code} is recorded."); return redirect(url_for("home"))

def visible(rid):
    r = db.get_or_404(ServiceRequest, rid)
    ok = me.role == "admin" or (me.role == "staff" and (r.staff_id == me.id or r.category == me.department)) \
        or (me.role == "user" and (r.user_id == me.id or any(v.user_id == me.id for v in r.upvotes)))
    if not ok: abort(403)
    return r

@app.route("/request/<int:rid>")
@login_required
def detail(rid):
    r = visible(rid)
    staff = User.query.filter_by(role="staff").all() if me.role == "admin" else []
    return view("detail.html", r=r, staff=staff)

@app.post("/request/<int:rid>/status")
@role("staff")
def status(rid):
    r, s, note = visible(rid), field("status"), field("remark")
    allowed = {"Submitted": ["In Progress", "Rejected"], "In Progress": ["Resolved", "Rejected"]}
    if s not in allowed.get(r.status, []): flash("That status change is not allowed.")
    elif s == "Rejected" and not note: flash("Add a remark to reject a request.")
    else:
        r.proof = save_image("proof") or r.proof
        r.staff_id = me.id
        r.resolved_at = now() if s == "Resolved" else None
        log(r, s, note); notify(r.user_id, r, f"status is now {s}")
        for v in r.upvotes: notify(v.user_id, r, f"status is now {s}")
        db.session.commit(); flash("Status updated.")
    return back(r)

@app.post("/request/<int:rid>/assign")
@role("admin")
def assign(rid):
    r = visible(rid)
    s = User.query.filter_by(id=request.form.get("staff", type=int), role="staff").first_or_404()
    r.staff_id, r.category = s.id, s.department
    log(r, r.status, f"Assigned to {s.name} ({s.department})"); notify(s.id, r, "assigned to you")
    db.session.commit(); flash("Request reassigned."); return back(r)

@app.post("/request/<int:rid>/reopen")
@role("user")
def reopen(rid):
    r = visible(rid)
    if r.user_id != me.id or not r.can_reopen or r.feedback: abort(403)
    r.resolved_at = None
    log(r, "Submitted", "Reopened by requester"); notify(r.staff_id, r, "reopened")
    db.session.commit(); return back(r)

@app.post("/request/<int:rid>/feedback")
@role("user")
def feedback(rid):
    r = visible(rid)
    stars = request.form.get("rating", type=int)
    if r.user_id != me.id or r.status != "Resolved" or r.feedback or stars not in range(1, 6): abort(400)
    db.session.add(Feedback(request_id=rid, rating=stars, comment=field("comment")))
    db.session.commit(); flash("Thanks for your feedback."); return back(r)

@app.route("/staff", methods=["GET", "POST"])
@role("admin")
def team():
    if request.method == "POST":
        name, email, pw, dep = field("name", 80), field("email", 120).lower(), request.form.get("password", ""), field("department")
        u = db.session.get(User, request.form.get("id", type=int) or 0)
        if u and u.role == "staff" and dep in CATS: u.department = dep
        elif name and "@" in email and len(pw) >= 8 and dep in CATS and not User.query.filter_by(email=email).first():
            db.session.add(User(name=name, email=email, password=generate_password_hash(pw), role="staff", department=dep))
        else: flash("Check the details: unique email and 8+ character password.")
        db.session.commit(); return redirect(url_for("team"))
    return view("team.html", staff=User.query.filter_by(role="staff").all())

@app.route("/notifications")
@login_required
def notifications():
    q = Notification.query.filter_by(user_id=me.id)
    items = [(n, n.read) for n in q.order_by(Notification.id.desc())]
    q.update({"read": True}); db.session.commit()
    return view("notifications.html", items=items)

@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
def oops(e):
    return view("error.html", e=e), e.code

with app.app_context(): db.create_all()
if __name__ == "__main__": app.run()
