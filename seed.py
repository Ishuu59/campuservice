from app import *
with app.app_context():
    db.drop_all(); db.create_all()
    pw = generate_password_hash("demo1234")
    def user(n, e, role="user", d=None):
        u = User(name=n, email=f"{e}@campus.edu", password=pw, role=role, department=d); db.session.add(u); return u
    user("Admin", "admin", "admin")
    staff = {d: user(n, e, "staff", d) for n, e, d in [("Kiran", "electrical", "Electrical"), ("Meena", "plumbing", "Plumbing"), ("Imran", "it", "Internet/IT")]}
    students = [user("Asha", "asha"), user("Ravi", "ravi")]
    db.session.flush()
    rows = [("Ceiling fan not working", "Electrical", "Main Block", "204", "Submitted", 70),
            ("Leaking tap", "Plumbing", "Hostel A", "G12", "In Progress", 30),
            ("Wi-Fi keeps dropping", "Internet/IT", "Library", "2F", "Submitted", 5),
            ("Projector will not start", "Classroom", "Main Block", "101", "Submitted", 55),
            ("Broken lab stool", "Laboratory", "Science Block", "L3", "Rejected", 90),
            ("Corridor needs cleaning", "Cleaning", "Hostel A", "F1", "Resolved", 40),
            ("Sparking switchboard", "Electrical", "Science Block", "L1", "Resolved", 20),
            ("LAN port dead", "Internet/IT", "CS Block", "Lab 2", "In Progress", 60)]
    for i, (t, c, b, room, s, age) in enumerate(rows):
        made = now() - timedelta(hours=age); st = staff.get(c)
        r = ServiceRequest(title=t, description=t + ". Please check it soon.", category=c, building=b, room=room, status=s,
            priority=PRIORITIES[i % 4], user_id=students[i % 2].id, staff_id=st.id if st else None, created_at=made,
            resolved_at=now() - timedelta(hours=3) if s == "Resolved" else None)
        db.session.add(r); db.session.flush(); r.code = f"CSR-{made.year}-{r.id:04d}"
        db.session.add(RequestLog(request_id=r.id, actor_id=r.user_id, new="Submitted", remark="Request created", at=made))
        if s != "Submitted":
            db.session.add(RequestLog(request_id=r.id, actor_id=st.id if st else 1, old="Submitted", new=s, remark="Updated by team"))
    db.session.commit(); print("Demo data ready.")
