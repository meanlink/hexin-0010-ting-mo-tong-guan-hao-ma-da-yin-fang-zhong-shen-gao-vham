from fastapi import HTTPException

from .enums import CellState

ROLLS = "SELECT * FROM serial_rolls ORDER BY code"
CELLS = "SELECT * FROM serial_cells WHERE roll_code=%s ORDER BY ordinal_num"


def lock_roll(db, code):
    roll = db.one("SELECT * FROM serial_rolls WHERE code=%s FOR UPDATE", (code,))
    if not roll:
        raise HTTPException(404, "该号卷未登记。")
    return roll


def cells_for_span(db, code, first, last):
    rows = db.all(
        """SELECT c.*, m.mark_code FROM serial_cells c
        LEFT JOIN pipe_marks m ON m.roll_code=c.roll_code AND m.ordinal_num=c.ordinal_num
        WHERE c.roll_code=%s AND c.ordinal_num BETWEEN %s AND %s ORDER BY c.ordinal_num""",
        (code, first, last),
    )
    if len(rows) != last - first + 1:
        raise HTTPException(409, "号段不完整或超出号卷。")
    return rows


def issue(db, code, interval):
    lock_roll(db, code)
    rows = cells_for_span(db, code, interval.first_num, interval.last_num)
    reserved = next((row for row in rows if row["cell_state"] != CellState.AVAILABLE or row["mark_code"]), None)
    if reserved:
        raise HTTPException(409, f"{reserved['ordinal_num']} 已被占用或留存，整段停止发放。")
    db.execute(
        """UPDATE serial_cells SET cell_state='issued',machine=%s
        WHERE roll_code=%s AND ordinal_num BETWEEN %s AND %s""",
        (interval.machine.value, code, interval.first_num, interval.last_num),
    )
    return cells_for_span(db, code, interval.first_num, interval.last_num)
