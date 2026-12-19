"""Attendance arithmetic and what may be saved, without a database."""

from types import SimpleNamespace

import pytest

from test_access import as_, client, users  # noqa: F401  (fixtures)

import routers.attendance as attendance
import routers.students as students
import services.firestore_db as firestore_db
from core.cache import cache


@pytest.fixture
def teacher(users):
    users.add("teacher", "t@example.com", created=5, claims={"role": "teacher", "status": "approved"})
    cache.invalidate_all()
    return as_("teacher")


def log(name, date, class_name="10", section="A"):
    return {"Name": name, "Date": date, "Time": "09:00:00", "Class": class_name, "Section": section}


def test_percentage_counts_only_days_attendance_was_taken(client, teacher, monkeypatch):
    monkeypatch.setattr(students, "get_all_students_from_metadata", lambda: [
        {"name": "Asha", "class_name": "10", "section": "A"},
        {"name": "Bilal", "class_name": "10", "section": "A"},
        {"name": "Chitra", "class_name": "9", "section": "B"},
        {"name": "Dev", "class_name": "8", "section": "C"},
    ])
    monkeypatch.setattr(students, "get_attendance_logs", lambda days=None: [
        log("Asha", "2026-12-14"), log("Asha", "2026-12-15"),
        log("Bilal", "2026-12-14"),
        log("Chitra", "2026-12-16", "9", "B"),
    ])
    answer = client.get("/students/with-attendance?refresh=true", headers=teacher).json()
    by_name = {s["name"]: s for s in answer["students"]}
    # Class 10-A met twice: Asha came both days, Bilal one of them.
    assert (by_name["Asha"]["attendance_pct"], by_name["Asha"]["days_held"]) == (100, 2)
    assert (by_name["Bilal"]["attendance_pct"], by_name["Bilal"]["days_held"]) == (50, 2)
    assert by_name["Chitra"]["attendance_pct"] == 100
    # No attendance was ever taken for 8-C: measured against the days the system was used at all.
    assert (by_name["Dev"]["attendance_pct"], by_name["Dev"]["days_held"]) == (0, 3)


def test_nobody_is_divided_by_zero(client, teacher, monkeypatch):
    monkeypatch.setattr(students, "get_all_students_from_metadata", lambda: [{"name": "Asha", "class_name": "10", "section": "A"}])
    monkeypatch.setattr(students, "get_attendance_logs", lambda days=None: [])
    answer = client.get("/students/with-attendance?refresh=true", headers=teacher).json()
    assert answer["students"][0]["attendance_pct"] == 0


def test_attendance_is_saved_only_for_registered_students(client, teacher, monkeypatch):
    saved = []
    monkeypatch.setattr(attendance, "_registered_student_names", lambda: {"Asha", "Bilal"})
    monkeypatch.setattr(firestore_db, "save_attendance_log", lambda name, *a, **k: saved.append(name) or True)
    monkeypatch.setattr(attendance, "bump_sync_version", lambda *a: 1)

    refused = client.post("/attendance/finalize", headers=teacher, json={
        "class_name": "10", "section": "A", "records": [{"name": "Asha"}, {"name": "Nobody Real"}],
    })
    assert refused.status_code == 400
    assert "Nobody Real" in refused.json()["detail"]
    assert saved == []

    accepted = client.post("/attendance/finalize", headers=teacher, json={
        "class_name": "10", "section": "A", "records": [{"name": "Asha"}, {"name": "Bilal", "source": "Manual"}],
    })
    assert accepted.status_code == 200
    assert saved == ["Asha", "Bilal"]


def test_deleting_many_records_goes_in_batches():
    commits = []

    class Batch:
        def __init__(self):
            self.count = 0

        def delete(self, ref):
            self.count += 1

        def commit(self):
            commits.append(self.count)

    db = SimpleNamespace(batch=Batch)
    docs = [SimpleNamespace(reference=i) for i in range(950)]
    assert firestore_db._delete_all(db, docs) == 950
    assert commits == [400, 400, 150]
    assert firestore_db._delete_all(db, []) == 0
