import json

from infra.db import tx
from .booster import fit
from .enums import HoldoutState
from .rolls import lock_roll

LATEST_RUN = """SELECT signature,evaluation,holdout_state FROM model_runs WHERE roll_code=%s
ORDER BY fitted_at DESC,signature DESC LIMIT 1"""

FEATURE_COLS = "glare_pct,confidence,offset_mm,missing_ticks,contrast"


def latest(db, roll):
    row = db.one(LATEST_RUN, (roll,))
    if not row:
        return None
    result = json.loads(row["evaluation"])
    result["holdout_state"] = row["holdout_state"]
    return result


def current_risk(db, roll, code):
    run = db.one(LATEST_RUN + " FOR SHARE", (roll,))
    return db.one(
        "SELECT risk FROM mark_risks WHERE signature=%s AND mark_code=%s FOR SHARE",
        (run["signature"], code),
    ) if run else None


def exclusions(db, roll):
    return {
        row["mark_code"]
        for row in db.all("SELECT mark_code FROM sample_exclusions WHERE roll_code=%s", (roll,))
    }


def training_samples(db, roll):
    """已判读的基准留样和完结样签；领错卷封废的样签不再进入训练或留出。"""
    return db.all(
        f"""SELECT CONCAT('ref-', reference_code) AS sample_code, NULL AS mark_code, {FEATURE_COLS}, defect
        FROM reference_impressions WHERE roll_code=%s
        UNION ALL
        SELECT CONCAT('mark-', mark_code) AS sample_code, mark_code, {FEATURE_COLS},
        CASE WHEN mark_state='scrapped' THEN 1 ELSE 0 END AS defect
        FROM pipe_marks WHERE roll_code=%s AND mark_state IN ('accepted','scrapped')
        AND mark_code NOT IN (SELECT mark_code FROM sample_exclusions WHERE roll_code=%s)
        ORDER BY sample_code""",
        (roll, roll, roll),
    )


def pending_samples(db, roll):
    return db.all(
        f"""SELECT mark_code,{FEATURE_COLS} FROM pipe_marks WHERE roll_code=%s AND mark_state='pending'
        AND mark_code NOT IN (SELECT mark_code FROM sample_exclusions WHERE roll_code=%s)
        ORDER BY mark_code""",
        (roll, roll),
    )


def record(db, roll, result, training, pending):
    """落账一次拟合：原值照存，留验状态按拟合实际取用的样签判定。"""
    used = {row["mark_code"] for row in training} | {row["mark_code"] for row in pending}
    used.discard(None)
    invalid = bool(used & exclusions(db, roll))
    holdout = HoldoutState.INVALID if invalid else HoldoutState.VALID
    result["holdout_state"] = holdout.value
    db.execute(
        """INSERT INTO model_runs(signature,roll_code,evaluation,holdout_state) VALUES (%s,%s,%s,%s)
        ON DUPLICATE KEY UPDATE evaluation=VALUES(evaluation),holdout_state=VALUES(holdout_state)""",
        (result["signature"], roll, json.dumps(result, ensure_ascii=False), holdout.value),
    )
    samples = [(row["sample_code"], row["mark_code"]) for row in training]
    samples += [(f"pending-{row['mark_code']}", row["mark_code"]) for row in pending]
    for sample_code, mark_code in samples:
        db.execute(
            """INSERT INTO model_fit_samples(signature,sample_code,mark_code) VALUES (%s,%s,%s)
            ON DUPLICATE KEY UPDATE mark_code=VALUES(mark_code)""",
            (result["signature"], sample_code, mark_code),
        )
    for mark in result["pending"]:
        db.execute(
            """INSERT INTO mark_risks(signature,mark_code,risk) VALUES (%s,%s,%s)
            ON DUPLICATE KEY UPDATE risk=VALUES(risk)""",
            (result["signature"], mark["mark_code"], mark["risk"]),
        )
    return result


def compute(db, roll):
    training = training_samples(db, roll)
    pending = pending_samples(db, roll)
    return record(db, roll, fit(training, pending), training, pending)


def job(payload):
    roll = payload["roll"]
    # 先在短事务里取快照，模型计算不占用号卷锁，封废不必等拟合跑完。
    with tx() as db:
        training = training_samples(db, roll)
        pending = pending_samples(db, roll)
    result = fit(training, pending)
    # 回写时再锁号卷重查排除：若拟合读取样签后封废才落账，本次留验判为失效。
    with tx() as db:
        lock_roll(db, roll)
        return record(db, roll, result, training, pending)
