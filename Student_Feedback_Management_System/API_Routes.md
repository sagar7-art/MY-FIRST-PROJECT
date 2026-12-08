# API Documentation

**Project:** Student Feedback Management System (Flask + SQLite)
**Base URL (local):** `http://127.0.0.1:5000`

The project has two parts:

1. A **JSON REST API** under `/api` (documented first).
2. **Web page routes** that return HTML for the browser (documented second).

---

## 1. JSON REST API

All requests and responses use JSON (`Content-Type: application/json`).
Endpoints marked **Admin** need a logged-in admin session: log in at `/admin/login` first. Without it they return `401 {"error": "Admin login required."}`.

| Method | Endpoint | Access | Purpose |
|--------|----------|--------|---------|
| GET | `/api/stats` | Public | Student count, feedback count, feedback per course |
| POST | `/api/students` | Public | Register a student |
| GET | `/api/students` | Admin | List students (optional `?q=` search) |
| DELETE | `/api/students/<id>` | Admin | Delete a student |
| POST | `/api/feedback` | Public | Submit feedback |
| GET | `/api/feedback` | Admin | List feedback (optional `?q=` search, `?course=` filter) |
| GET | `/api/feedback/<id>` | Admin | Get one feedback record |
| PUT | `/api/feedback/<id>` | Admin | Update a feedback record |
| DELETE | `/api/feedback/<id>` | Admin | Delete a feedback record |

### Request bodies

`POST /api/students`
```json
{ "student_name": "Ali Khan", "course": "Software Engineering" }
```

`POST /api/feedback` and `PUT /api/feedback/<id>`
```json
{ "student_name": "Ali Khan", "course": "Software Engineering", "feedback": "Great course" }
```

### Example responses

`201 Created` (POST /api/feedback)
```json
{ "id": "3f1c...", "student_name": "Ali Khan", "course": "Software Engineering", "feedback": "Great course" }
```

`GET /api/stats`
```json
{ "students": 1, "feedbacks": 3, "feedback_by_course": [ { "course": "Software Engineering", "total": 3 } ] }
```

### Status codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 201 | Record created |
| 400 | Body is not JSON, or fields are missing/empty (response lists the `fields`) |
| 401 | Admin login required |
| 404 | Record or endpoint not found |

### Example (curl)

```bash
# Submit feedback
curl -X POST http://127.0.0.1:5000/api/feedback \
  -H "Content-Type: application/json" \
  -d '{"student_name":"Ali","course":"SE","feedback":"Great"}'

# Read stats
curl http://127.0.0.1:5000/api/stats

# Admin: log in, then list feedback
curl -c cookies.txt -d "username=admin&password=admin123" http://127.0.0.1:5000/admin/login
curl -b cookies.txt http://127.0.0.1:5000/api/feedback
```

---

## 2. Web page routes (HTML)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/` | Home page: counts, recent feedback, feedback by course |
| GET, POST | `/students/register` | Student registration form |
| GET, POST | `/feedback/submit` | Feedback form |
| GET, POST | `/admin/login` | Admin login |
| GET | `/admin/logout` | Sign out |
| GET | `/admin` | Admin dashboard with search (login required) |
| GET, POST | `/admin/feedback/<id>/edit` | Edit feedback (login required) |
| POST | `/admin/feedback/<id>/delete` | Delete feedback (login required) |
| POST | `/admin/student/<id>/delete` | Delete student (login required) |

## Database tables (SQLite)

- `students` (`id`, `student_name`, `course`)
- `feedbacks` (`id`, `student_name`, `course`, `feedback`)

## Configuration (environment variables)

`FLASK_SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `FLASK_DEBUG`
