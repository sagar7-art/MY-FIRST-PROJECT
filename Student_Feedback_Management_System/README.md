# Student Feedback Management System

A Flask and SQLite college project with student registration, feedback submission, and an administrator dashboard.

## Included files

- `app.py` — supplied Flask backend
- `templates/` — all HTML/Jinja templates required by the backend
- `static/css/style.css` — responsive, simple college-project styling
- `requirements.txt` — Flask dependency
- `.gitignore` — excludes local database, virtual environment, secrets and Python cache

## Run locally

1. Install Python 3.
2. Open a terminal in this project directory.
3. Create and activate a virtual environment (recommended).
4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Run the application:

   ```bash
   python app.py
   ```

   Set `FLASK_DEBUG=1` first if you want Flask debug mode (off by default).

6. Open `http://127.0.0.1:5000/` in your browser.

The SQLite database `student_feedback.db` is created automatically when the application starts.

## Admin login for local development

The backend defaults to username `admin` and password `admin123` if environment variables are not set. These are development defaults only. Before deployment, set strong values for `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and `FLASK_SECRET_KEY`. Do not commit real credentials or student records to a public repository.

## Routes

- `/` — home page and feedback statistics
- `/students/register` — student registration
- `/feedback/submit` — feedback submission
- `/admin/login` — administrator login
- `/admin` — protected dashboard and search
- `/admin/feedback/<feedback_id>/edit` — edit feedback
- `/admin/feedback/<feedback_id>/delete` — delete feedback
- `/admin/student/<student_id>/delete` — delete student
- `/admin/logout` — administrator logout

The app has server-rendered HTML pages **and** a JSON REST API under `/api` (for example `GET /api/stats`, `POST /api/feedback`, and admin-only `GET/PUT/DELETE /api/feedback/<id>`). See `API_Routes.md` for the full documentation.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## AI assistance

AI tools were used to help generate code snippets, develop the API and improve the implementation.
