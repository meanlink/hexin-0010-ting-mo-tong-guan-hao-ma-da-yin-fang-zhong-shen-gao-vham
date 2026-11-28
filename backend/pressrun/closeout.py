from fastapi import HTTPException

from .enums import CellState, Disposition, HoldoutState, SealoutReason
from .rolls import cells_for_span, lock_roll

# 领错卷的号段可能还没扫样、已扫样待判，或已复判隔离；这些都要能整段封废。
WRONG_ROLL_STATES = {CellState.ISSUED, CellState.MARKED, CellState.QUARANTINE}


def _holdout_state(db, roll, marks):
    """按拟合实际取用过的样签，决定既有模型留验是失效还是待核。"""
    for run in db.all("SELECT signature FROM model_runs WHERE roll_code=%s", (roll,)):
        signature = run["signature"]
        recorded = db.one(
            "SELECT 1 AS present FROM model_fit_samples WHERE signature=%s LIMIT 1",
            (signature,),
        )
        if not recorded:
            # 迁移前的老模型没有逐样签台账，查不清是否用过这段样签，只能标待核。
            db.execute(
                "UPDATE model_runs SET holdout_state=%s WHERE signature=%s AND holdout_state<>%s",
                (HoldoutState.UNVERIFIED.value, signature, HoldoutState.INVALID.value),
            )
            continue
        trained = {
            row["mark_code"]
            for row in db.all(
                """SELECT mark_code FROM model_fit_samples
                WHERE signature=%s AND mark_code IS NOT NULL""",
                (signature,),
            )
        }
        if trained & marks:
            db.execute(
                "UPDATE model_runs SET holdout_state=%s WHERE signature=%s",
                (HoldoutState.INVALID.value, signature),
            )


def register(db, roll, values, actor):
    lock_roll(db, roll)
    rows = cells_for_span(db, roll, values.first_num, values.last_num)
    releasing = values.disposition == Disposition.RELEASE
    wrong_roll = values.reason == SealoutReason.WRONG_ROLL
    if wrong_roll and actor["role"] != "admin":
        raise HTTPException(403, "领错卷由主值注明封废。")
    if releasing:
        allowed = {CellState.ISSUED}
    elif wrong_roll:
        allowed = WRONG_ROLL_STATES
    else:
        allowed = {CellState.QUARANTINE}
    for row in rows:
        if row["cell_state"] == CellState.RETAINED:
            raise HTTPException(409, f"{row['ordinal_num']} 已关联合格管件，不能释放或再发放。")
        if row["cell_state"] not in allowed or row["machine"] != values.machine:
            raise HTTPException(409, f"{row['ordinal_num']} 的当前状态或领用工位不符合封存单。")
        if releasing and row["mark_code"]:
            raise HTTPException(409, "有现场印记的号码不得释放。")
    if db.one("SELECT code FROM sealouts WHERE code=%s", (values.code,)):
        raise HTTPException(409, "封存单编号已使用。")
    inserted = db.execute(
        """INSERT INTO sealouts(code,roll_code,first_num,last_num,disposition,machine,clerk,note,reason)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE code=code""",
        (values.code, roll, values.first_num, values.last_num, values.disposition.value,
         values.machine.value, actor["email"], values.note, values.reason.value),
    )
    if not inserted:
        raise HTTPException(409, "封存单编号已使用。")
    db.execute(
        """UPDATE serial_cells SET cell_state=%s,machine=%s
        WHERE roll_code=%s AND ordinal_num BETWEEN %s AND %s""",
        (CellState.AVAILABLE.value if releasing else CellState.VOID.value,
         None if releasing else values.machine.value, roll, values.first_num, values.last_num),
    )
    if wrong_roll:
        # 封废单落账之后才登记排除，事务失败回滚时不留半截影响。
        marks = {row["mark_code"] for row in rows if row["mark_code"]}
        for mark in marks:
            db.execute(
                """INSERT INTO sample_exclusions(roll_code,mark_code,sealout_code)
                VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE sealout_code=VALUES(sealout_code)""",
                (roll, mark, values.code),
            )
        if marks:
            _holdout_state(db, roll, marks)
    return db.one("SELECT * FROM sealouts WHERE code=%s", (values.code,))
