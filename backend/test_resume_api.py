from datetime import datetime, timezone
from io import BytesIO

from fastapi.testclient import TestClient
from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.main import app
from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.resume import Resume
from app.api.routes import resumes as resume_routes
from app.services import resume_service
from app.models.match_history import MatchHistory
from app.models.job import Job

# -------------------------
# Fake database
# -------------------------

class FakeDB:
    def __init__(self):
        self.added_objects = []
        self.committed = False
        self.resumes = []
        self.matches = []

    def add(self, obj):
        self.added_objects.append(obj)

    def delete(self, obj):
        if obj in self.resumes:
            self.resumes.remove(obj)

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        obj.id = 1
        obj.created_at = datetime.utcnow()
        obj.updated_at = datetime.utcnow()

    def query(self, model):
        self.queried_model = model

        if model is Resume:
            self.results = self.resumes
        elif model is MatchHistory:
            self.results = self.matches
        elif model is Job:
            self.results = self.jobs
        else:
            self.results = []

        return self

    def filter(self, *conditions):
        for condition in conditions:
            field_name = condition.left.key
            expected_value = condition.right.value

            self.results = [
                obj for obj in self.results
                if getattr(obj, field_name) == expected_value
            ]

        return self

    def first(self):
        return self.results[0] if self.results else None
    def order_by(self, ordering):
        self.ordering = ordering
        return self

    def all(self):
        return self.results

fake_user = User(
    id=123,
    email="test@example.com",
    password_hash="fake_hash",
    full_name="Test User",
)

fake_db = FakeDB()


def override_get_current_user():
    return fake_user


def override_get_db():
    yield fake_db


app.dependency_overrides[get_current_user] = override_get_current_user
app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


# -------------------------
# Tests
# -------------------------

def test_upload_pdf_resume(monkeypatch, tmp_path):
    monkeypatch.setattr(
        resume_service,
        "RESUME_STORAGE_DIR",
        tmp_path,
    )

    monkeypatch.setattr(
        resume_routes,
        "extract_text_from_pdf",
        lambda file_path: "Extracted PDF resume text",
    )

    response = client.post(
        "/resumes/upload",
        files={
            "file": (
                "resume.pdf",
                b"fake pdf content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["filename"] == "resume.pdf"
    assert data["id"] == 1

    assert fake_db.committed is True

    saved_resume = fake_db.added_objects[-1]

    assert saved_resume.user_id == 123
    assert saved_resume.filename == "resume.pdf"
    assert saved_resume.extracted_text == "Extracted PDF resume text"


def test_upload_docx_resume(monkeypatch, tmp_path):
    monkeypatch.setattr(
        resume_service,
        "RESUME_STORAGE_DIR",
        tmp_path,
    )

    monkeypatch.setattr(
        resume_routes,
        "extract_text_from_docx",
        lambda file_path: "Extracted DOCX resume text",
        raising=False,
    )

    response = client.post(
        "/resumes/upload",
        files={
            "file": (
                "resume.docx",
                b"fake docx content",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["filename"] == "resume.docx"
    assert data["id"] == 1

    saved_resume = fake_db.added_objects[-1]

    assert saved_resume.user_id == 123
    assert saved_resume.filename == "resume.docx"
    assert saved_resume.extracted_text == "Extracted DOCX resume text"


def test_upload_unsupported_file_returns_400(monkeypatch, tmp_path):
    monkeypatch.setattr(
        resume_service,
        "RESUME_STORAGE_DIR",
        tmp_path,
    )

    response = client.post(
        "/resumes/upload",
        files={
            "file": (
                "resume.txt",
                b"some text",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Only PDF and DOCX files are supported"

def test_upload_resume_returns_parsed_data(monkeypatch, tmp_path):
    monkeypatch.setattr(
        resume_service,
        "RESUME_STORAGE_DIR",
        tmp_path,
    )

    monkeypatch.setattr(
        resume_routes,
        "extract_text_from_pdf",
        lambda file_path: "Raw resume text",
    )

    parsed_resume = {
        "summary": "Software Engineer",
        "skills": ["Python", "React"],
        "education": [],
        "experience": [],
        "projects": [],
        "certifications": [],
        "contact": {
            "email": "test@example.com",
            "phone": None,
            "linkedin": None,
            "github": None,
        },
    }

    monkeypatch.setattr(
        resume_routes,
        "parse_resume",
        lambda text: parsed_resume,
        raising=False,
    )

    response = client.post(
        "/resumes/upload",
        files={
            "file": (
                "resume.pdf",
                b"fake pdf content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["filename"] == "resume.pdf"
    assert data["parsed_data"] == parsed_resume
    
    saved_resume = fake_db.added_objects[-1]

    assert saved_resume.extracted_text == "Raw resume text"
    assert saved_resume.parsed_data == parsed_resume

def test_upload_resume_with_empty_extracted_text_returns_400(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(
        resume_service,
        "RESUME_STORAGE_DIR",
        tmp_path,
    )

    monkeypatch.setattr(
        resume_routes,
        "extract_text_from_pdf",
        lambda file_path: "",
    )

    response = client.post(
        "/resumes/upload",
        files={
            "file": (
                "empty_resume.pdf",
                b"fake pdf content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Resume text cannot be empty"

def test_match_resume_to_job(monkeypatch):
    parsed_resume = {
        "skills": ["Python", "FastAPI", "React"],
    }

    resume = Resume(
        id=1,
        user_id=123,
        filename="resume.pdf",
        file_path="fake/path/resume.pdf",
        extracted_text="Fake resume text",
        parsed_data=parsed_resume,
    )

    # Fake the database query
    class FakeQuery:
        def filter(self, *args, **kwargs):
            return self

        def first(self):
            return resume

    monkeypatch.setattr(
        fake_db,
        "query",
        lambda model: FakeQuery(),
        raising=False,
    )

    expected_match_result = {
        "matched_skills": ["Python", "FastAPI"],
        "missing_skills": ["AWS", "Docker"],
        "match_percentage": 50.0,
        "total_skills": 4,
        "matched_count": 2,
        "missing_count": 2,
    }

    # Mock the matching service
    monkeypatch.setattr(
        resume_routes,
        "match_resume_to_job",
        lambda parsed_data, job_description: expected_match_result,
        raising=False,
    )

    response = client.post(
        "/resumes/1/match",
        json={
            "job_description": (
                "We are looking for a Python and FastAPI developer "
                "with AWS and Docker experience."
            ),
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["resume_id"] == 1
    assert data["matched_skills"] == ["Python", "FastAPI"]
    assert data["missing_skills"] == ["AWS", "Docker"]
    assert data["match_percentage"] == 50.0
    assert data["total_skills"] == 4
    assert data["matched_count"] == 2
    assert data["missing_count"] == 2

def test_match_resume_not_found(monkeypatch):
    class FakeQuery:
        def filter(self, *args, **kwargs):
            return self

        def first(self):
            return None

    monkeypatch.setattr(
        fake_db,
        "query",
        lambda model: FakeQuery(),
        raising=False,
    )

    response = client.post(
        "/resumes/999/match",
        json={
            "job_description": "Python developer with FastAPI experience",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found"

def test_match_resume_with_empty_job_description_returns_422():
    response = client.post(
        "/resumes/1/match",
        json={
            "job_description": "   ",
        },
    )

    assert response.status_code == 422

def test_match_resume_with_oversized_job_description_returns_422():
    response = client.post(
        "/resumes/1/match",
        json={
            "job_description": "A" * 50001,
        },
    )

    assert response.status_code == 422

def test_match_resume_success():
    resume = Resume(
        id=1,
        user_id=123,
        filename="test_resume.pdf",
        file_path="uploads/test_resume.pdf",
        parsed_data={
            "skills": ["Python", "FastAPI", "SQL"],
        },
    )
    fake_db.resumes.clear()
    fake_db.added_objects.clear()
    fake_db.committed = False

    fake_db.resumes.append(resume)

    response = client.post(
        "/resumes/1/match",
        json={
            "job_description": "Python developer with FastAPI experience",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["resume_id"] == 1
    assert "matched_skills" in data
    assert "missing_skills" in data
    assert "match_percentage" in data
    assert fake_db.committed is True

    saved_match = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, MatchHistory)
    )

    assert saved_match.user_id == 123
    assert saved_match.resume_id == 1
    assert saved_match.job_description == (
        "Python developer with FastAPI experience"
    )
    assert saved_match.match_result == {
        key: value
        for key, value in data.items()
        if key != "resume_id"
    }

def test_get_match_history():
    fake_db.resumes.clear()
    fake_db.added_objects.clear()

    match = MatchHistory(
        id=1,
        user_id=123,
        resume_id=1,
        job_description="Python developer with FastAPI experience",
        match_result={
            "matched_skills": ["Python", "FastAPI"],
            "missing_skills": ["AWS"],
            "match_percentage": 66.67,
            "total_skills": 3,
            "matched_count": 2,
            "missing_count": 1,
        },
        created_at=datetime.now(timezone.utc),
    )

    fake_db.matches = [match]

    response = client.get("/matches/")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["id"] == 1
    assert data[0]["resume_id"] == 1
    assert data[0]["match_result"]["match_percentage"] == 66.67
    assert data[0]["job_description"] == (
        "Python developer with FastAPI experience"
    )

def test_get_match_history_only_returns_current_users_matches():
    fake_db.matches.clear()

    own_match = MatchHistory(
        id=1,
        user_id=123,
        resume_id=1,
        job_description="Python developer",
        match_result={"match_percentage": 90.0},
        created_at=datetime.now(timezone.utc),
    )

    another_users_match = MatchHistory(
        id=2,
        user_id=456,
        resume_id=2,
        job_description="Java developer",
        match_result={"match_percentage": 80.0},
        created_at=datetime.now(timezone.utc),
    )

    fake_db.matches.extend([own_match, another_users_match])

    response = client.get("/matches/")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["user_id"] == 123
    assert data[0]["id"] == 1


def test_match_resume_against_saved_job():
    resume = Resume(
        id=1,
        user_id=123,
        filename="test_resume.pdf",
        file_path="uploads/test_resume.pdf",
        parsed_data={
            "skills": ["Python", "FastAPI", "SQL"],
        },
    )

    job = Job(
        id=1,
        user_id=123,
        title="Backend Engineer",
        company="Google",
        job_description=(
            "Looking for a Python developer "
            "with FastAPI and PostgreSQL experience."
        ),
    )

    fake_db.resumes.clear()
    fake_db.jobs = [job]
    fake_db.matches.clear()
    fake_db.added_objects.clear()
    fake_db.committed = False

    fake_db.resumes.append(resume)

    response = client.post("/resumes/1/match/1")

    assert response.status_code == 200

    data = response.json()

    assert data["resume_id"] == 1
    assert data["job_id"] == 1

    assert "matched_skills" in data
    assert "missing_skills" in data
    assert "match_percentage" in data

    assert fake_db.committed is True

    saved_match = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, MatchHistory)
    )

    assert saved_match.user_id == 123
    assert saved_match.resume_id == 1
    assert saved_match.job_description == job.job_description
    assert saved_match.match_result["match_percentage"] == data["match_percentage"]


def test_match_resume_against_another_users_job_returns_404():
    resume = Resume(
        id=1,
        user_id=123,
        filename="test_resume.pdf",
        file_path="uploads/test_resume.pdf",
        parsed_data={"skills": ["Python", "FastAPI"]},
    )

    job = Job(
        id=2,
        user_id=456,
        title="Backend Engineer",
        company="Google",
        job_description="Python and FastAPI required.",
    )

    fake_db.resumes.clear()
    fake_db.jobs = [job]
    fake_db.matches.clear()
    fake_db.added_objects.clear()
    fake_db.committed = False

    fake_db.resumes.append(resume)

    response = client.post("/resumes/1/match/2")

    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found"
    assert fake_db.committed is False


def test_match_another_users_resume_against_saved_job_returns_404():
    resume = Resume(
        id=1,
        user_id=456,
        filename="another_user_resume.pdf",
        file_path="uploads/another_user_resume.pdf",
        parsed_data={"skills": ["Python", "FastAPI"]},
    )

    job = Job(
        id=2,
        user_id=123,
        title="Backend Engineer",
        company="Google",
        job_description="Python and FastAPI required.",
    )

    fake_db.resumes.clear()
    fake_db.jobs = [job]
    fake_db.matches.clear()
    fake_db.added_objects.clear()
    fake_db.committed = False

    fake_db.resumes.append(resume)

    response = client.post("/resumes/1/match/2")

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found"
    assert fake_db.committed is False


def test_delete_resume_success(monkeypatch, tmp_path):
    resume_file = tmp_path / "resume.pdf"
    resume_file.write_bytes(b"fake resume content")

    resume = Resume(
        id=10,
        user_id=123,
        filename="resume.pdf",
        file_path=str(resume_file),
        extracted_text="Resume text",
        parsed_data={"skills": ["Python"]},
    )

    fake_db.resumes.clear()
    fake_db.resumes.append(resume)
    fake_db.committed = False

    response = client.delete("/resumes/10")

    assert response.status_code == 200
    assert response.json()["message"] == "Resume deleted successfully"
    assert not resume_file.exists()
    assert fake_db.committed is True


def test_delete_resume_not_found():
    fake_db.resumes.clear()

    response = client.delete("/resumes/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found"


def test_delete_another_users_resume_returns_404(tmp_path):
    resume_file = tmp_path / "another_user_resume.pdf"
    resume_file.write_bytes(b"another user's resume")

    resume = Resume(
        id=20,
        user_id=456,
        filename="another_user_resume.pdf",
        file_path=str(resume_file),
        extracted_text="Resume text",
        parsed_data={"skills": ["Java"]},
    )

    fake_db.resumes.clear()
    fake_db.resumes.append(resume)

    response = client.delete("/resumes/20")

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found"
    assert resume_file.exists()
