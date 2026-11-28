import random

from .analytics import compute

ROLLS = (
    ("R-2608", "桥舟 · 8 月铜管尾号卷", 301, 318),
    ("R-2609", "桥舟 · 9 月复打备用卷", 401, 414),
)
INITIAL = {
    301: ("retained", "M-A"), 302: ("issued", "M-A"), 303: ("quarantine", "M-A"),
    304: ("marked", "M-B"), 311: ("issued", "M-B"), 312: ("marked", "M-A"),
    313: ("void", "M-B"),
}
DEMO_MARKS = (
    ("MP-301", 301, "M-A", "铜弯头#B03", 6, .96, .24, 0, .8, "accepted", "三点复扫均与原号一致。", "operator@demo.test"),
    ("MP-303", 303, "M-A", "直通管#S11", 89, .33, 4.2, 6, .18, "scrapped", "复核残缺刻印后隔离待封。", "operator@demo.test"),
    ("MP-304", 304, "M-B", "分歧样#H18", 93, .20, 4.8, 8, .24, "pending", "", None),
    ("MP-312", 312, "M-A", "直通管#S22", 13, .94, .21, 0, .73, "pending", "", None),
    ("MP-313", 313, "M-B", "练机样#N08", 58, .3, 4.3, 6, .22, "scrapped", "缺笔和偏边同时存在，保留追索号。", "operator@demo.test"),
)


def known_samples(code, seed):
    randomizer = random.Random(seed)
    for i in range(160):
        glare = round(randomizer.uniform(3, 96), 2)
        confidence = round(randomizer.uniform(.2, .99), 3)
        offset = round(randomizer.uniform(.12, 4.9), 2)
        missing = randomizer.choices(range(8), [24, 16, 13, 11, 7, 6, 4, 2])[0]
        contrast = round(randomizer.uniform(.13, .96), 3)
        bad = (confidence < .5 and missing >= 1) or offset > 3.55 or missing >= 5
        yield (f"{code}-REF-{i+1:03d}", code, glare, confidence, offset, missing, contrast, int(bad))


def seed(db):
    for roll_index, (code, label, start, last) in enumerate(ROLLS):
        db.execute(
            """INSERT INTO serial_rolls(code,label,from_num,to_num) VALUES (%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE code=code""", (code, label, start, last),
        )
        for number in range(start, last + 1):
            state, machine = INITIAL.get(number, ("available", None))
            db.execute(
                """INSERT INTO serial_cells(roll_code,ordinal_num,cell_state,machine)
                VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE ordinal_num=ordinal_num""",
                (code, number, state, machine),
            )
        for sample in known_samples(code, 822+roll_index):
            db.execute(
                """INSERT INTO reference_impressions(reference_code,roll_code,glare_pct,confidence,
                offset_mm,missing_ticks,contrast,defect) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE reference_code=reference_code""",
                sample,
            )
    for mark, *fields in DEMO_MARKS:
        db.execute(
            """INSERT INTO pipe_marks(mark_code,roll_code,ordinal_num,machine,pipe_alias,glare_pct,confidence,
            offset_mm,missing_ticks,contrast,mark_state,review_note,reviewed_by)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE mark_code=mark_code""",
            (mark, "R-2608", *fields),
        )
    db.execute(
        """INSERT INTO sealouts(code,roll_code,first_num,last_num,disposition,machine,clerk,note,closed_at)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE code=code""",
        ("CL-260800", "R-2608", 313, 313, "void", "M-B", "operator@demo.test",
         "练机样 N08 缺笔，作废号保留于卷尾。", "2026-11-24 16:16:00"),
    )
    for code, *_ in ROLLS:
        if not db.one("SELECT signature FROM model_runs WHERE roll_code=%s LIMIT 1", (code,)):
            compute(db, code)
    return {name: db.one(f"SELECT COUNT(*) AS total FROM {name}")["total"] for name in
            ("serial_rolls", "serial_cells", "pipe_marks", "reference_impressions", "model_runs", "mark_risks", "sealouts")}
