# Student Records

A small server-rendered Flask and SQLite app for practicing the full CRUD workflow. Browse and search student records, add new students, view details, edit entries, and confirm before deleting.

## Run locally

Requires Python 3.9 or newer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. The app creates `instance/records.db` automatically and adds three example records the first time it starts. Changes are saved in SQLite and remain available after restarting the app.

For deployment, set a private random `SECRET_KEY` environment variable. The built-in fallback key is only for local practice. To enable Flask's development reloader while working locally, set `FLASK_DEBUG=1` before running the app; do not enable debug mode in production.
