import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_course_platform.db"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-not-for-production"
os.environ["ADMIN_EMAIL"] = "admin@example.com"
os.environ["ADMIN_PASSWORD"] = "SecureTest123!"

from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


def setup_module():
    Base.metadata.drop_all(bind=engine)


def teardown_module():
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    Path("test_course_platform.db").unlink(missing_ok=True)


def test_student_registration_login_enrollment_and_duplicate_rejection():
    with TestClient(app) as client:
        registered = client.post("/api/auth/register", json={"full_name": "Тест Студент", "email": "student@example.com", "password": "Student123!"})
        assert registered.status_code == 201
        token = registered.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        courses = client.get("/api/courses")
        assert courses.status_code == 200
        assert len(courses.json()) >= 1
        course_id = courses.json()[0]["id"]

        enrolled = client.post(f"/api/courses/{course_id}/enroll", headers=headers)
        assert enrolled.status_code == 201
        assert enrolled.json()["course"]["id"] == course_id
        duplicate = client.post(f"/api/courses/{course_id}/enroll", headers=headers)
        assert duplicate.status_code == 409
        assert len(client.get("/api/enrollments/me", headers=headers).json()) == 1

        login = client.post("/api/auth/login", json={"email": "student@example.com", "password": "Student123!"})
        assert login.status_code == 200
        assert login.json()["user"]["role"] == "student"


def test_only_admin_can_manage_courses():
    with TestClient(app) as client:
        student = client.post("/api/auth/register", json={"full_name": "Қарапайым Студент", "email": "student2@example.com", "password": "Student123!"})
        student_headers = {"Authorization": f"Bearer {student.json()['access_token']}"}
        payload = {"title": "Жаңа сынақ курсы", "category": "Тест", "description": "Тексеруге арналған жеткілікті сипаттама.", "instructor": "Тест Оқытушы", "duration_hours": 4, "level": "Бастапқы"}
        assert client.post("/api/courses", headers=student_headers, json=payload).status_code == 403

        admin = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "SecureTest123!"})
        assert admin.status_code == 200
        admin_headers = {"Authorization": f"Bearer {admin.json()['access_token']}"}
        created = client.post("/api/courses", headers=admin_headers, json=payload)
        assert created.status_code == 201
        course_id = created.json()["id"]
        assert client.patch(f"/api/courses/{course_id}", headers=admin_headers, json={**payload, "title": "Өңделген сынақ курсы"}).json()["title"] == "Өңделген сынақ курсы"


def test_course_application_is_saved_and_admin_only_can_review_it():
    with TestClient(app) as client:
        course_id = client.get("/api/courses").json()[0]["id"]
        application = client.post("/api/applications", json={"course_id": course_id, "full_name": "Өтінім Тексеру", "email": "applicant@example.com", "phone": "+77001234567", "preferred_time": "Жұмыс күндері кешке", "message": "Курс бағдарламасын жіберіңіз"})
        assert application.status_code == 201
        assert application.json()["email_notifications_configured"] is False
        assert client.get("/api/admin/applications").status_code == 401

        admin = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "SecureTest123!"})
        admin_headers = {"Authorization": f"Bearer {admin.json()['access_token']}"}
        applications = client.get("/api/admin/applications", headers=admin_headers)
        assert applications.status_code == 200
        assert applications.json()[0]["email"] == "applicant@example.com"
        assert applications.json()[0]["instructor"]
