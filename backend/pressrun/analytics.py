import json

from infra.db import tx
from .booster import fit
from .rolls import lock_roll

LATEST_RUN = """SELECT signature,evaluation FROM model_runs WHERE roll_code=%s
ORDER BY fitted_at DESC,signature DESC LIMIT 1"""

FEATURE_COLS = "glare_pct,confidence,offset_mm,missing_ticks,contrast"


def latest(db, roll):
    row = db.one(LATEST_RUN, (roll,))
    return json.loads(row["evaluation"]) if row else None


def current_risk(db, roll, code):
    run = db.one(LATEST_RUN + " FOR SHARE", (roll,))
    return db.one(
        "SELECT risk FROM mark_risks WHERE signature=%s AND mark_code=%s FOR SHARE",
        (run["signature"], code),
    ) if run else None


def compute(db, roll):
    training = db.all(
        f"""SELECT CONCAT('ref-', reference_code) AS sample_code, {FEATURE_COLS}, defect
        FROM reference_impressions WHERE roll_code=%s
        UNION ALL
        SELECT CONCAT('mark-', mark_code) AS sample_code, {FEATURE_COLS},
        CASE WHEN mark_state='scrapped' THEN 1 ELSE 0 END AS defect
        FROM pipe_marks WHERE roll_code=%s AND mark_state IN ('accepted','scrapped')
        ORDER BY sample_code""",
        (roll, roll),
    )
    pending = db.all(
        f"SELECT mark_code,{FEATURE_COLS} FROM pipe_marks WHERE roll_code=%s AND mark_state='pending' ORDER BY mark_code",
        (roll,),
    )
    result = fit(training, pending)
    db.execute(
        """INSERT INTO model_runs(signature,roll_code,evaluation) VALUES (%s,%s,%s)
        ON DUPLICATE KEY UPDATE signature=VALUES(signature)""",
        (result["signature"], roll, json.dumps(result, ensure_ascii=False)),
    )
    for mark in result["pending"]:
        db.execute(
            """INSERT INTO mark_risks(signature,mark_code,risk) VALUES (%s,%s,%s)
            ON DUPLICATE KEY UPDATE risk=VALUES(risk)""",
            (result["signature"], mark["mark_code"], mark["risk"]),
        )
    return result


def job(payload):
    roll = payload["roll"]
    with tx() as db:
        lock_roll(db, roll)
        return compute(db, roll)
