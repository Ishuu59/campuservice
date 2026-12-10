# Campus Service Portal
Needs Python 3.10+.

Windows (PowerShell):

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install --no-binary=SQLAlchemy -r requirements.txt
    .\.venv\Scripts\python.exe seed.py
    .\.venv\Scripts\python.exe app.py

Mac/Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python seed.py
    python app.py

`seed.py` resets the demo data. The site opens at http://127.0.0.1:5000.

The Windows install command uses SQLAlchemy's source distribution to avoid Application Control blocking its compiled extension.

Password for all demo accounts: demo1234
admin@campus.edu, electrical@campus.edu, plumbing@campus.edu, it@campus.edu, asha@campus.edu, ravi@campus.edu
Internet is needed for styles, fonts, icons and charts.
Optional: copy .env.example to .env and set SECRET_KEY.
