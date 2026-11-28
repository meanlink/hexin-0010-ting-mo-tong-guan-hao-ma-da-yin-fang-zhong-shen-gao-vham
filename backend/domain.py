from fastapi import APIRouter, Depends

from infra.auth import access
from infra.db import tx
from infra.queue import enqueue

from pressrun import analytics, closeout, inspection, rolls
from pressrun.demo import seed
from pressrun.schemas import CloseoutInput, MarkInput, ReviewInput, Span

router = APIRouter()
JOBS = {"fit-impression-risk": analytics.job}
read = Depends(access())
write = Depends(access("operator", "admin"))


@router.get("/rolls", dependencies=[read])
def list_rolls():
    with tx() as db:
        return db.all(rolls.ROLLS)


@router.get("/rolls/{roll}/cells", dependencies=[read])
def serial_register(roll: str):
    with tx() as db:
        return db.all(rolls.CELLS, (roll,))


@router.post("/rolls/{roll}/issue", dependencies=[write])
def issue_numbers(roll: str, values: Span):
    with tx() as db:
        return rolls.issue(db, roll, values)


@router.get("/rolls/{roll}/marks", dependencies=[read])
def scan_log(roll: str):
    with tx() as db:
        return db.all(inspection.READ, (roll,))


@router.post("/rolls/{roll}/marks", status_code=201, dependencies=[write])
def scan_mark(roll: str, values: MarkInput):
    with tx() as db:
        return inspection.submit(db, roll, values)


@router.put("/marks/{code}/verdict")
def review_mark(code: str, values: ReviewInput, actor=write):
    with tx() as db:
        return inspection.review(db, code, values, actor)


@router.get("/rolls/{roll}/model", dependencies=[read])
def read_model(roll: str):
    with tx() as db:
        return analytics.latest(db, roll)


@router.post("/rolls/{roll}/model", status_code=202, dependencies=[write])
def run_model(roll: str):
    with tx() as db:
        rolls.lock_roll(db, roll)
    return {"job_id": enqueue("fit-impression-risk", {"roll": roll})}


@router.get("/rolls/{roll}/sealouts", dependencies=[read])
def list_sealouts(roll: str):
    with tx() as db:
        return db.all("SELECT * FROM sealouts WHERE roll_code=%s ORDER BY closed_at DESC,code", (roll,))


@router.post("/rolls/{roll}/sealouts", status_code=201)
def sealout(roll: str, values: CloseoutInput, actor=write):
    with tx() as db:
        return closeout.register(db, roll, values, actor)
