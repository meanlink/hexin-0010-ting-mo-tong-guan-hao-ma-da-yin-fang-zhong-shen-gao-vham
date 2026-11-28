from fastapi import HTTPException

from .enums import CellState, Disposition
from .rolls import cells_for_span, lock_roll


def register(db, roll, values, actor):
    lock_roll(db, roll)
    rows = cells_for_span(db, roll, values.first_num, values.last_num)
    releasing = values.disposition == Disposition.RELEASE
    required = CellState.ISSUED if releasing else CellState.QUARANTINE
    for row in rows:
        if row["cell_state"] == CellState.RETAINED:
            raise HTTPException(409, f"{row['ordinal_num']} 已关联合格管件，不能释放或再发放。")
        if row["cell_state"] != required or row["machine"] != values.machine:
            raise HTTPException(409, f"{row['ordinal_num']} 的当前状态或领用工位不符合封存单。")
        if releasing and row["mark_code"]:
            raise HTTPException(409, "有现场印记的号码不得释放。")
    if db.one("SELECT code FROM sealouts WHERE code=%s", (values.code,)):
        raise HTTPException(409, "封存单编号已使用。")
    inserted = db.execute(
        """INSERT INTO sealouts(code,roll_code,first_num,last_num,disposition,machine,clerk,note)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE code=code""",
        (values.code, roll, values.first_num, values.last_num, values.disposition.value,
         values.machine.value, actor["email"], values.note),
    )
    if not inserted:
        raise HTTPException(409, "封存单编号已使用。")
    db.execute(
        """UPDATE serial_cells SET cell_state=%s,machine=%s
        WHERE roll_code=%s AND ordinal_num BETWEEN %s AND %s""",
        (CellState.AVAILABLE.value if releasing else CellState.VOID.value,
         None if releasing else values.machine.value, roll, values.first_num, values.last_num),
    )
    return db.one("SELECT * FROM sealouts WHERE code=%s", (values.code,))
