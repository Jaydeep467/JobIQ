import pytest

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.job import Job

# -------------------------
# Fake database
# -------------------------

class FakeDB:
    def __init__(self):
        self.added_objects = []
        self.committed = False
        self.jobs = []

    def add(self, obj):
        self.added_objects.append(obj)
        self.jobs.append(obj)

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        obj.id = 1
        obj.created_at = datetime.utcnow()
        obj.updated_at = datetime.utcnow()
    def query(self, model):
        self.queried_model = model
        self.results = self.jobs
        return self

    def filter(self, *conditions):
        self.results = [
            job for job in self.results
            if all([
                job.id == 1,
                job.user_id == 123,
            ])
        ]
        return self

    def order_by(self, ordering):
        self.ordering = ordering
        return self

    def all(self):
        return self.results
    def first(self):
        return self.results[0] if self.results else None
    def delete(self, obj):
        self.jobs.remove(obj)

fake_user = User(
    id=123,
    email="test@example.com",
    password_hash="fake_hash",
    full_name="Test User",
)

# fake_db = FakeDB()


def override_get_current_user():
    return fake_user


@pytest.fixture
def fake_db():
    return FakeDB()


@pytest.fixture
def client(fake_db):
    def override_get_db():
        yield fake_db

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_db] = override_get_db

    test_client = TestClient(app)

    yield test_client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(previous_overrides)


# -------------------------
# Tests
# -------------------------

def test_create_job(client, fake_db):
    response = client.post(
        "/jobs",
        json={
            "title": "Software Engineer",
            "company": "Google",
            "location": "Mountain View, CA",
            "job_description": (
                "We are looking for a Python developer "
                "with FastAPI and PostgreSQL experience."
            ),
            "source_url": "https://example.com/jobs/123",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["id"] == 1
    assert data["title"] == "Software Engineer"
    assert data["company"] == "Google"
    assert data["location"] == "Mountain View, CA"
    assert data["job_description"] == (
        "We are looking for a Python developer "
        "with FastAPI and PostgreSQL experience."
    )
    assert data["source_url"] == "https://example.com/jobs/123"

    assert fake_db.committed is True

    saved_job = fake_db.added_objects[-1]

    assert saved_job.user_id == 123
    assert saved_job.title == "Software Engineer"
    assert saved_job.company == "Google"

def test_create_job_without_optional_fields(client, fake_db):
    response = client.post(
        "/jobs",
        json={
            "title": "Backend Engineer",
            "company": "Amazon",
            "job_description": "Looking for a backend engineer.",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == "Backend Engineer"
    assert data["company"] == "Amazon"
    assert data["location"] is None
    assert data["source_url"] is None

    saved_job = fake_db.added_objects[-1]

    assert saved_job.location is None
    assert saved_job.source_url is None

def test_create_job_with_empty_title_returns_422(client):
    response = client.post(
        "/jobs",
        json={
            "title": "   ",
            "company": "Google",
            "job_description": "Python developer required.",
        },
    )

    assert response.status_code == 422

def test_create_job_with_empty_company_returns_422(client):
    response = client.post(
        "/jobs",
        json={
            "title": "Software Engineer",
            "company": "   ",
            "job_description": "Python developer required.",
        },
    )

    assert response.status_code == 422

def test_create_job_with_empty_job_description_returns_422(client):
    response = client.post(
        "/jobs",
        json={
            "title": "Software Engineer",
            "company": "Google",
            "job_description": "   ",
        },
    )

    assert response.status_code == 422

def test_create_job_with_oversized_job_description_returns_422(client):
    response = client.post(
        "/jobs",
        json={
            "title": "Software Engineer",
            "company": "Google",
            "job_description": "A" * 50001,
        },
    )

    assert response.status_code == 422

def test_create_job_with_missing_required_fields_returns_422(client):
    response = client.post(
        "/jobs",
        json={
            "location": "Mumbai",
        },
    )

    assert response.status_code == 422

def test_list_jobs_returns_only_current_users_jobs(client, fake_db):
    own_job = Job(
        id=1,
        user_id=123,
        title="Backend Engineer",
        company="Google",
        job_description="Python and FastAPI experience required.",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    another_users_job = Job(
        id=2,
        user_id=456,
        title="Frontend Engineer",
        company="Amazon",
        job_description="React and TypeScript experience required.",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    fake_db.jobs.extend([own_job, another_users_job])

    response = client.get("/jobs")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["id"] == 1
    assert data[0]["title"] == "Backend Engineer"
    assert data[0]["company"] == "Google"

def test_get_job_by_id(client, fake_db):
    job = Job(
        id=1,
        user_id=123,
        title="Backend Engineer",
        company="Google",
        job_description="Python and FastAPI experience required.",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    fake_db.jobs.append(job)

    response = client.get("/jobs/1")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == 1
    assert data["title"] == "Backend Engineer"
    assert data["company"] == "Google"

def test_delete_job(client, fake_db):
    job = Job(
        id=1,
        user_id=123,
        title="Backend Engineer",
        company="Google",
        job_description="Python and FastAPI experience required.",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    fake_db.jobs.append(job)

    response = client.delete("/jobs/1")

    assert response.status_code == 204
    assert job not in fake_db.jobs