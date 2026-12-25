"""Tests for app.api.jobs: the SQLite job and event store."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.api.jobs import DailyLimitReached, JobStore
from app.schemas import ProgressEvent


class Clock:
    def __init__(self) -> None:
        self.value = datetime(2026, 11, 16, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(tmp_path: Path, clock: Clock) -> JobStore:
    return JobStore(tmp_path / "sub" / "jobs.db", now=clock)


def event(job_id: str, type_: str = "agent_started") -> ProgressEvent:
    return ProgressEvent(job_id=job_id, type=type_, agent="Researcher", message="m")  # type: ignore[arg-type]


def test_create_and_get(store: JobStore, clock: Clock) -> None:
    job_id = store.create("ما هي الطاقة؟", "quick")
    job = store.get(job_id)
    assert job is not None
    assert (job.question, job.depth, job.status) == ("ما هي الطاقة؟", "quick", "queued")
    assert job.created_at == clock.value
    assert store.get("nope") is None


def test_the_database_folder_is_created(tmp_path: Path) -> None:
    JobStore(tmp_path / "a" / "b" / "jobs.db")
    assert (tmp_path / "a" / "b" / "jobs.db").exists()


def test_status_moves_forward_only(store: JobStore) -> None:
    job_id = store.create("q", "quick")
    assert store.start(job_id)
    assert not store.start(job_id)  # already running
    assert store.finish(job_id, "completed", '{"x": 1}')
    job = store.get(job_id)
    assert job is not None
    assert (job.status, job.result_json) == ("completed", '{"x": 1}')
    assert job.finished_at is not None
    assert not store.finish(job_id, "failed", "{}")  # ended jobs stay ended
    assert not store.fail(job_id, "late")


def test_fail_adds_a_job_failed_event(store: JobStore) -> None:
    job_id = store.create("q", "quick")
    assert store.fail(job_id, "boom")
    job = store.get(job_id)
    assert job is not None
    assert (job.status, job.error) == ("failed", "boom")
    [(_, last)] = store.events_after(job_id)
    assert (last.type, last.message) == ("job_failed", "boom")


def test_overdue_jobs_fail_and_a_late_result_is_dropped(store: JobStore, clock: Clock) -> None:
    slow = store.create("slow", "quick")
    fresh = store.create("fresh", "quick")
    queued = store.create("queued", "quick")
    store.start(slow)
    clock.advance(500)
    store.start(fresh)
    clock.advance(500)  # slow: 1000 s running, fresh: 500 s

    assert store.expire_overdue(960) == [slow]
    assert store.expire_overdue(960) == []  # only once
    assert store.get(fresh).status == "running"  # type: ignore[union-attr]
    assert store.get(queued).status == "queued"  # type: ignore[union-attr]
    job = store.get(slow)
    assert job is not None
    assert job.status == "failed"
    assert job.error == "Timed out: no result after 960 s."
    assert not store.finish(slow, "completed", "{}")  # the worker thread finished too late


def test_fail_unfinished_cleans_up_after_a_restart(store: JobStore) -> None:
    running, queued, done = (store.create(q, "quick") for q in ("a", "b", "c"))
    store.start(running)
    store.start(done)
    store.finish(done, "completed", "{}")
    assert store.fail_unfinished("server restarted") == 2
    assert store.get(running).status == "failed"  # type: ignore[union-attr]
    assert store.get(queued).error == "server restarted"  # type: ignore[union-attr]
    assert store.get(done).status == "completed"  # type: ignore[union-attr]


def test_events_are_numbered_per_store_and_filtered_by_job(store: JobStore) -> None:
    a, b = store.create("a", "quick"), store.create("b", "quick")
    first = store.add_event(event(a))
    store.add_event(event(b))
    third = store.add_event(event(a, "agent_finished"))
    assert first < third
    assert [seq for seq, _ in store.events_after(a)] == [first, third]
    [(seq, ev)] = store.events_after(a, first)
    assert (seq, ev.type, ev.agent) == (third, "agent_finished", "Researcher")
    assert store.events_after(a, third) == []


def test_two_store_objects_share_the_file(tmp_path: Path) -> None:
    writer, reader = JobStore(tmp_path / "j.db"), JobStore(tmp_path / "j.db")
    job_id = writer.create("q", "deep")
    writer.add_event(event(job_id))
    assert reader.get(job_id) is not None
    assert len(reader.events_after(job_id)) == 1


def test_finish_saves_the_final_events_only_if_it_wins(store: JobStore) -> None:
    job_id = store.create("q", "quick")
    store.start(job_id)
    assert store.finish(job_id, "completed", "{}", events=[event(job_id, "job_completed")])
    assert [e.type for _, e in store.events_after(job_id)] == ["job_completed"]
    other = store.create("q", "quick")
    store.start(other)
    store.fail(other, "Timed out")
    assert not store.finish(other, "completed", "{}", events=[event(other, "job_completed")])
    assert [e.type for _, e in store.events_after(other)] == ["job_failed"]


# --- runs per rolling 24 hours (DECISIONS #117) ---


def test_no_limit_by_default(store: JobStore) -> None:
    for _ in range(10):
        store.create("q", "quick")


def test_limit_counts_jobs_of_the_last_24_hours(store: JobStore, clock: Clock) -> None:
    store.create("q1", "quick", max_per_day=2)
    clock.advance(3600)
    store.create("q2", "quick", max_per_day=2)
    with pytest.raises(DailyLimitReached) as caught:
        store.create("q3", "quick", max_per_day=2)
    # The first job leaves the window 23 h after the second was created.
    assert caught.value.retry_after_s == 23 * 3600 + 1
    assert caught.value.limit == 2
    clock.advance(23 * 3600 + 1)
    store.create("q3", "quick", max_per_day=2)  # q1 is now older than 24 h


def test_failed_jobs_count_too(store: JobStore) -> None:
    job_id = store.create("q1", "quick", max_per_day=1)
    store.fail(job_id, "boom")
    with pytest.raises(DailyLimitReached):
        store.create("q2", "quick", max_per_day=1)


def test_a_refused_job_is_not_stored(store: JobStore) -> None:
    store.create("q1", "quick", max_per_day=1)
    with pytest.raises(DailyLimitReached):
        store.create("q2", "quick", max_per_day=1)
    with store._connect() as db:
        assert db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 1


def test_retry_after_waits_for_enough_jobs_to_leave(store: JobStore, clock: Clock) -> None:
    for _ in range(3):
        store.create("q", "quick")  # created without a limit, e.g. before it was set
        clock.advance(600)
    with pytest.raises(DailyLimitReached) as caught:
        store.create("q", "quick", max_per_day=2)
    # 3 jobs (at 0, 10 and 20 min), limit 2: the first two must leave. "Now" is 30 min, and
    # the 2nd job (10 min) leaves the window at 24 h 10 min, i.e. in 24 h - 20 min.
    assert caught.value.retry_after_s == 24 * 3600 - 1200 + 1


def test_two_requests_at_once_cannot_both_take_the_last_slot(tmp_path: Path) -> None:
    import threading

    path = tmp_path / "jobs.db"
    JobStore(path)
    results: list[str] = []
    barrier = threading.Barrier(8)

    def worker() -> None:
        store = JobStore(path)  # one store per thread, like separate requests
        barrier.wait()
        try:
            store.create("q", "quick", max_per_day=3)
            results.append("ok")
        except DailyLimitReached:
            results.append("refused")

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == ["ok"] * 3 + ["refused"] * 5
