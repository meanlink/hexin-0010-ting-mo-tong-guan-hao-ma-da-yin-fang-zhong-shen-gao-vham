from fastapi import HTTPException

from .analytics import current_risk
from .enums import CellState, Verdict
from .features import FEATURES, Impression
from .rolls import cells_for_span, lock_roll

HIGH_RISK = .7
READ = """SELECT m.*, (e.mark_code IS NOT NULL) AS excluded FROM pipe_marks m
LEFT JOIN sample_exclusions e ON e.mark_code=m.mark_code
WHERE m.roll_code=%s ORDER BY m.ordinal_num DESC"""


def submit(db, roll, values):
    lock_roll(db, roll)
    current = cells_for_span(db, roll, values.ordinal_num, values.ordinal_num)[0]
    if current["cell_state"] != CellState.ISSUED or current["mark_code"]:
        raise HTTPException(409, "编号未发放或已有印记。重复刻印不能登记。")
    if current["machine"] != values.machine:
        raise HTTPException(409, "实际打印机和号段领用工位不一致。")
    if db.one("SELECT mark_code FROM pipe_marks WHERE mark_code=%s", (values.mark_code,)):
        raise HTTPException(409, "印记登记号已使用。")
    inserted = db.execute(
        """INSERT INTO pipe_marks(mark_code,roll_code,ordinal_num,machine,pipe_alias,glare_pct,
        confidence,offset_mm,missing_ticks,contrast,mark_state) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending')
        ON DUPLICATE KEY UPDATE mark_code=mark_code""",
        (values.mark_code, roll, values.ordinal_num, values.machine.value, values.pipe_alias,
         *Impression.read({key: getattr(values, key) for key in FEATURES}).vector),
    )
    if not inserted:
        raise HTTPException(409, "印记号或管件号码已使用。")
    db.execute(
        "UPDATE serial_cells SET cell_state='marked' WHERE roll_code=%s AND ordinal_num=%s",
        (roll, values.ordinal_num),
    )
    return db.one("SELECT * FROM pipe_marks WHERE mark_code=%s", (values.mark_code,))


def review(db, code, values, actor):
    mark = db.one("SELECT roll_code FROM pipe_marks WHERE mark_code=%s", (code,))
    if not mark:
        raise HTTPException(404, "找不到这个管件印记。")
    roll = mark["roll_code"]
    lock_roll(db, roll)
    mark = db.one("SELECT * FROM pipe_marks WHERE mark_code=%s FOR UPDATE", (code,))
    if mark["mark_state"] != "pending":
        raise HTTPException(409, "印记已经定性，保留原复核记录。")
    if db.one("SELECT mark_code FROM sample_exclusions WHERE mark_code=%s", (code,)):
        raise HTTPException(409, "领错卷封废的样签不再用于判读。")
    if values.decision == Verdict.ACCEPTED:
        assessment = current_risk(db, roll, code)
        if not assessment:
            raise HTTPException(409, "须先计算该印记的模型风险。")
        if assessment["risk"] >= HIGH_RISK and actor["role"] != "admin":
            raise HTTPException(403, "高风险样签由主值复核，普通工位不可判合格。")
    db.execute(
        "UPDATE pipe_marks SET mark_state=%s,review_note=%s,reviewed_by=%s WHERE mark_code=%s",
        (values.decision.value, values.note, actor["email"], code),
    )
    cell_state = CellState.RETAINED if values.decision == Verdict.ACCEPTED else CellState.QUARANTINE
    db.execute(
        "UPDATE serial_cells SET cell_state=%s WHERE roll_code=%s AND ordinal_num=%s",
        (cell_state.value, roll, mark["ordinal_num"]),
    )
    return db.one("SELECT * FROM pipe_marks WHERE mark_code=%s", (code,))
