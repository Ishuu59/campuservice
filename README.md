# Campus Service Portal
Needs Python 3.10+.

    python -m venv venv
    venv\Scripts\activate        (Mac/Linux: source venv/bin/activate)
    pip install -r requirements.txt
    python seed.py               (resets demo data)
    python app.py                (open http://127.0.0.1:5000)

If Windows blocks SQLAlchemy's compiled extension with an Application Control error, install the dependencies with `pip install --no-binary=SQLAlchemy -r requirements.txt`.

Password for all demo accounts: demo1234
admin@campus.edu, electrical@campus.edu, plumbing@campus.edu, it@campus.edu, asha@campus.edu, ravi@campus.edu
Internet is needed for styles, fonts, icons and charts.
Optional: copy .env.example to .env and set SECRET_KEY.
