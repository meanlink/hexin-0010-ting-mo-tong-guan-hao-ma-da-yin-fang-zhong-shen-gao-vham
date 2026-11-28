import json

import pytest
from fastapi import HTTPException

from pressrun import analytics, closeout
from pressrun.schemas import CloseoutInput

from conftest import add_mark, add_run, holdout, issue

ACTOR = {"email": "admin@demo.test", "role": "admin"}


def sealout(db, code, first, last, disposition="void", reason="wrong_roll", machine="M-A", actor=ACTOR):
    values = CloseoutInput(
        code=code, first_num=first, last_num=last, machine=machine,
        disposition=disposition, reason=reason, note="领错卷，整段封废留痕。",
    )
    return closeout.register(db, "R-2608", values, actor)


def excluded(db):
    return {row["mark_code"] for row in db.all("SELECT mark_code FROM sample_exclusions")}


def test_wrong_roll_voids_whole_span_and_excludes_samples(db, roll):
    issue(db, [305, 306])
    add_mark(db, "MP-305", 305, state="scrapped")
    add_mark(db, "MP-306", 306, state="scrapped")
    add_run(db, "SIG-A", used_marks=["MP-305"])

    entry = sealout(db, "CL-WRONG", 305, 306)

    assert entry["reason"] == "wrong_roll"
    assert entry["disposition"] == "void"
    states = {row["ordinal_num"]: row["cell_state"] for row in db.all(
        "SELECT ordinal_num,cell_state FROM serial_cells WHERE ordinal_num BETWEEN 305 AND 306")}
    assert states == {305: "void", 306: "void"}
    assert excluded(db) == {"MP-305", "MP-306"}
    # 拟合用过 305，这次封废让留验失效；原值照存。
    run = db.one("SELECT evaluation,holdout_state FROM model_runs WHERE signature=%s", ("SIG-A",))
    assert run["holdout_state"] == "invalid"
    assert json.loads(run["evaluation"])["auc"] == 0.93


def test_wrong_roll_covers_issued_marked_and_quarantine(db, roll):
    issue(db, [305, 306])
    add_mark(db, "MP-306", 306, state="pending")
    db.execute(
        "UPDATE serial_cells SET cell_state=%s WHERE roll_code=%s AND ordinal_num=%s",
        ("quarantine", "R-2608", 305),
    )
    sealout(db, "CL-MIX", 305, 306)
    assert excluded(db) == {"MP-306"}


def test_regular_void_still_requires_quarantine(db, roll):
    issue(db, [305])
    with pytest.raises(HTTPException) as error:
        sealout(db, "CL-REG", 305, 305, disposition="void", reason="regular",
                actor={"email": "operator@demo.test", "role": "operator"})
    assert error.value.status_code == 409
    assert excluded(db) == set()


def test_only_lead_clerk_may_mark_wrong_roll(db, roll):
    issue(db, [305])
    with pytest.raises(HTTPException) as error:
        sealout(db, "CL-WRONG", 305, 305, actor={"email": "operator@demo.test", "role": "operator"})
    assert error.value.status_code == 403
    assert excluded(db) == set()
    assert db.one("SELECT COUNT(*) AS n FROM sealouts")["n"] == 0


def test_wrong_roll_rejects_release_and_retained(db, roll):
    with pytest.raises(ValueError):
        CloseoutInput(code="CL-X", first_num=305, last_num=305, machine="M-A",
                      disposition="release", reason="wrong_roll", note="领错卷整段封废。")

    issue(db, [301])
    add_mark(db, "MP-301", 301)
    with pytest.raises(HTTPException) as error:
        sealout(db, "CL-RET", 301, 301)
    assert error.value.status_code == 409


def test_holdout_only_invalidates_runs_that_used_the_sample(db, roll):
    issue(db, [305, 307])
    add_mark(db, "MP-305", 305, state="scrapped")
    add_mark(db, "MP-307", 307, state="pending")
    add_run(db, "SIG-USED", used_marks=["MP-305"])
    add_run(db, "SIG-CLEAN", used_marks=["MP-307"])

    sealout(db, "CL-305", 305, 305)

    assert holdout(db, "SIG-USED") == "invalid"   # 拟合用过 -> 失效
    assert holdout(db, "SIG-CLEAN") == "valid"    # 确认没用过 -> 照常
    # 未扫样的封废样段不产生排除，也不影响任何留验。
    issue(db, [308])
    sealout(db, "CL-308", 308, 308)
    assert excluded(db) == {"MP-305"}
    assert holdout(db, "SIG-CLEAN") == "valid"


def test_legacy_run_without_ledger_is_marked_unverified(db, roll):
    issue(db, [305])
    add_mark(db, "MP-305", 305, state="scrapped")
    add_run(db, "SIG-LEGACY", ledger=False, holdout="valid")
    add_run(db, "SIG-DONE", used_marks=["MP-305"], holdout="invalid")

    sealout(db, "CL-305", 305, 305)

    assert holdout(db, "SIG-LEGACY") == "unverified"  # 查不清用过没 -> 待核
    assert holdout(db, "SIG-DONE") == "invalid"       # 已失效不被降级为待核


def savepoint(db):
    from contextlib import contextmanager

    connection = db.connection
    connection.execute("SAVEPOINT seal")

    @contextmanager
    def unit():
        try:
            yield db
        except BaseException:
            connection.execute("ROLLBACK TO seal")
            connection.execute("RELEASE seal")
            raise
        connection.execute("RELEASE seal")

    return unit()


def test_failed_sealout_retry_leaves_no_side_effects(db, roll):
    """封废失败后重试：没落账的封存单不改样签和留验，重试可正常落账。"""
    issue(db, [305])
    add_mark(db, "MP-305", 305, state="scrapped")
    add_run(db, "SIG-A", used_marks=["MP-305"])

    real_execute = db.execute
    crashed = {"done": False}

    def crashing_execute(sql, params=()):
        if not crashed["done"] and "UPDATE serial_cells" in sql:
            crashed["done"] = True
            raise RuntimeError("数据库连接中断")
        return real_execute(sql, params)

    values = CloseoutInput(code="CL-FAIL", first_num=305, last_num=305, machine="M-A",
                           disposition="void", reason="wrong_roll", note="领错卷整段封废留痕。")
    db.execute = crashing_execute
    with pytest.raises(RuntimeError):
        with savepoint(db):
            closeout.register(db, "R-2608", values, ACTOR)
    db.execute = real_execute

    assert excluded(db) == set()
    assert holdout(db, "SIG-A") == "valid"
    assert db.one("SELECT COUNT(*) AS n FROM sealouts")["n"] == 0
    assert db.one("SELECT cell_state FROM serial_cells WHERE ordinal_num=%s", (305,))["cell_state"] == "quarantine"

    # 重试成功。
    entry = closeout.register(db, "R-2608", values, ACTOR)
    assert entry["code"] == "CL-FAIL"
    assert excluded(db) == {"MP-305"}
    assert holdout(db, "SIG-A") == "invalid"


def test_duplicate_sealout_code_is_rejected(db, roll):
    issue(db, [305, 306])
    add_mark(db, "MP-305", 305, state="scrapped")
    add_mark(db, "MP-306", 306, state="scrapped")
    sealout(db, "CL-DUP", 305, 305)

    with pytest.raises(HTTPException) as error:
        sealout(db, "CL-DUP", 306, 306)
    assert error.value.status_code == 409
    assert excluded(db) == {"MP-305"}
    assert db.one("SELECT COUNT(*) AS n FROM sealouts")["n"] == 1


def test_excluded_pending_mark_cannot_be_reviewed(db, roll):
    from pressrun import inspection
    from pressrun.schemas import ReviewInput

    issue(db, [305])
    add_mark(db, "MP-305", 305, state="pending")
    sealout(db, "CL-305", 305, 305)

    with pytest.raises(HTTPException) as error:
        inspection.review(db, "MP-305", ReviewInput(decision="scrapped", note="补判作废并隔离留痕。"), ACTOR)
    assert error.value.status_code == 409


def test_fit_drops_excluded_labels_from_training_and_pending(db, roll):
    issue(db, [305, 306])
    add_mark(db, "MP-305", 305, state="scrapped")
    add_mark(db, "MP-306", 306, state="pending")
    sealout(db, "CL-305", 305, 306)

    training = analytics.training_samples(db, roll)
    pending = analytics.pending_samples(db, roll)
    assert all(row["mark_code"] != "MP-305" for row in training)
    assert all(row["mark_code"] != "MP-306" for row in pending)


def test_concurrent_sealout_after_fit_snapshot_invalidates_holdout(db, roll):
    """拟合先取了这段样签，封废后才落账：本次留验标失效，原值照存。"""
    issue(db, [305])
    add_mark(db, "MP-305", 305, state="scrapped")
    add_run(db, "SIG-OLD", used_marks=["MP-305"])

    training = analytics.training_samples(db, roll)
    pending = analytics.pending_samples(db, roll)
    assert any(row["mark_code"] == "MP-305" for row in training)
    # 拟合已读取样签，此时封废才完成。
    sealout(db, "CL-RACE", 305, 305)

    result = {"signature": "SIG-NEW", "auc": 0.91, "samples": 31, "pending": []}
    analytics.record(db, roll, result, training, pending)

    saved = db.one("SELECT evaluation,holdout_state FROM model_runs WHERE signature=%s", ("SIG-NEW",))
    assert saved["holdout_state"] == "invalid"
    assert json.loads(saved["evaluation"])["auc"] == 0.91


def test_fit_that_only_scored_the_pending_sample_still_invalidates(db, roll):
    """待判样签虽未进训练，拟合也取用过它的读数，留验同样标失效。"""
    issue(db, [305])
    add_mark(db, "MP-305", 305, state="pending")

    training = analytics.training_samples(db, roll)
    pending = analytics.pending_samples(db, roll)
    assert any(row["mark_code"] == "MP-305" for row in pending)
    sealout(db, "CL-PENDING", 305, 305)

    result = {"signature": "SIG-P", "auc": 0.88, "samples": 31,
              "pending": [{"mark_code": "MP-305", "risk": 0.81}]}
    analytics.record(db, roll, result, training, pending)

    assert holdout(db, "SIG-P") == "invalid"


def test_sealout_succeeds_while_fit_is_running(db, roll, monkeypatch):
    """封废不等拟合：拟合快照不持锁，封废可在计算期间完成。"""
    issue(db, [305])
    add_mark(db, "MP-305", 305, state="scrapped")
    order = []

    monkeypatch.setattr(analytics, "fit", lambda training, pending: order.append("fit") or {
        "signature": "SIG-X", "auc": 0.9, "samples": 31, "pending": [],
    })

    real_lock = analytics.lock_roll
    monkeypatch.setattr(analytics, "lock_roll", lambda db_, code: order.append("lock") or real_lock(db_, code))

    class Tx:
        def __enter__(self):
            return db

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(analytics, "tx", lambda: Tx())
    analytics.job({"roll": roll})

    # 计算在取得号卷锁之前完成，读快照阶段不阻塞封废。
    assert order == ["fit", "lock"]
    assert db.one("SELECT holdout_state FROM model_runs WHERE signature=%s", ("SIG-X",))["holdout_state"] == "valid"
