"""SQLite-backed test harness for the pressrun domain.

The production stack runs MySQL; these tests reuse the real query code by
translating the handful of MySQL-only constructs and running them on an
in-memory SQLite schema that mirrors migrations/30_press.sql + 31_wrong_roll.sql.
"""

import re
import sqlite3

import pytest

SCHEMA = """
CREATE TABLE serial_rolls (
    code TEXT PRIMARY KEY, label TEXT NOT NULL, from_num INT NOT NULL, to_num INT NOT NULL);
CREATE TABLE serial_cells (
    roll_code TEXT NOT NULL, ordinal_num INT NOT NULL, cell_state TEXT NOT NULL, machine TEXT,
    PRIMARY KEY(roll_code, ordinal_num));
CREATE TABLE pipe_marks (
    mark_code TEXT PRIMARY KEY, roll_code TEXT NOT NULL, ordinal_num INT NOT NULL,
    machine TEXT NOT NULL, pipe_alias TEXT NOT NULL, glare_pct REAL NOT NULL,
    confidence REAL NOT NULL, offset_mm REAL NOT NULL, missing_ticks INT NOT NULL,
    contrast REAL NOT NULL, mark_state TEXT NOT NULL,
    review_note TEXT NOT NULL DEFAULT '', reviewed_by TEXT,
    UNIQUE(roll_code, ordinal_num));
CREATE TABLE reference_impressions (
    reference_code TEXT PRIMARY KEY, roll_code TEXT NOT NULL, glare_pct REAL NOT NULL,
    confidence REAL NOT NULL, offset_mm REAL NOT NULL, missing_ticks INT NOT NULL,
    contrast REAL NOT NULL, defect INT NOT NULL);
CREATE TABLE model_runs (
    signature TEXT PRIMARY KEY, roll_code TEXT NOT NULL, evaluation TEXT NOT NULL,
    fitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    holdout_state TEXT NOT NULL DEFAULT 'valid');
CREATE TABLE mark_risks (
    signature TEXT NOT NULL, mark_code TEXT NOT NULL, risk REAL NOT NULL,
    PRIMARY KEY(signature, mark_code));
CREATE TABLE sealouts (
    code TEXT PRIMARY KEY, roll_code TEXT NOT NULL, first_num INT NOT NULL, last_num INT NOT NULL,
    disposition TEXT NOT NULL, machine TEXT NOT NULL, clerk TEXT NOT NULL, note TEXT NOT NULL,
    closed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reason TEXT NOT NULL DEFAULT 'regular');
CREATE TABLE sample_exclusions (
    roll_code TEXT NOT NULL, mark_code TEXT NOT NULL, sealout_code TEXT NOT NULL,
    excluded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(roll_code, mark_code));
CREATE TABLE model_fit_samples (
    signature TEXT NOT NULL, sample_code TEXT NOT NULL, mark_code TEXT,
    PRIMARY KEY(signature, sample_code));
"""


def translate(sql):
    sql = sql.replace("%s", "?")
    sql = re.sub(r"\s+FOR\s+(UPDATE|SHARE)", "", sql, flags=re.I)
    sql = re.sub(r"CONCAT\('ref-', reference_code\)", "('ref-' || reference_code)", sql)
    sql = re.sub(r"CONCAT\('mark-', mark_code\)", "('mark-' || mark_code)", sql)
    match = re.search(r"\s+ON DUPLICATE KEY UPDATE\s+(.+)$", sql, flags=re.I | re.S)
    if match:
        assignments = [part.strip() for part in match.group(1).split(",")]
        if all(re.fullmatch(r"(\w+)=\1", part) for part in assignments):
            replacement = " ON CONFLICT DO NOTHING"
        else:
            sets = ", ".join(
                re.sub(r"VALUES\((\w+)\)", r"excluded.\1", part, flags=re.I)
                for part in assignments
            )
            replacement = " ON CONFLICT DO UPDATE SET " + sets
        sql = sql[:match.start()] + replacement
    return sql


class Session:
    def __init__(self, connection):
        self.connection = connection

    def one(self, sql, params=()):
        cursor = self.connection.execute(translate(sql), params)
        row = cursor.fetchone()
        return dict(row) if row is not None else None

    def all(self, sql, params=()):
        return [dict(row) for row in self.connection.execute(translate(sql), params).fetchall()]

    def execute(self, sql, params=()):
        cursor = self.connection.execute(translate(sql), params)
        return cursor.rowcount


class Database:
    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self.session = Session(self.connection)

    def close(self):
        self.connection.close()


@pytest.fixture
def db():
    database = Database()
    yield database.session
    database.close()


@pytest.fixture
def roll(db):
    db.execute(
        "INSERT INTO serial_rolls(code,label,from_num,to_num) VALUES (%s,%s,%s,%s)",
        ("R-2608", "测试号卷", 301, 318),
    )
    for number in range(301, 319):
        db.execute(
            "INSERT INTO serial_cells(roll_code,ordinal_num,cell_state,machine) VALUES (%s,%s,%s,%s)",
            ("R-2608", number, "available", None),
        )
    return "R-2608"


def issue(db, numbers, machine="M-A", roll="R-2608"):
    for number in numbers:
        db.execute(
            "UPDATE serial_cells SET cell_state=%s,machine=%s WHERE roll_code=%s AND ordinal_num=%s",
            ("issued", machine, roll, number),
        )


def add_mark(db, code, number, state="accepted", machine="M-A", roll="R-2608"):
    db.execute(
        """INSERT INTO pipe_marks(mark_code,roll_code,ordinal_num,machine,pipe_alias,glare_pct,
        confidence,offset_mm,missing_ticks,contrast,mark_state,review_note,reviewed_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (code, roll, number, machine, "直通管#T", 12.0, .91, .22, 0, .77, state,
         "已复核" if state != "pending" else "", "operator@demo.test" if state != "pending" else None),
    )
    db.execute(
        "UPDATE serial_cells SET cell_state=%s,machine=%s WHERE roll_code=%s AND ordinal_num=%s",
        ("retained" if state == "accepted" else "quarantine" if state == "scrapped" else "marked",
         machine, roll, number),
    )


def add_run(db, signature, used_marks=(), holdout="valid", ledger=True, roll="R-2608"):
    db.execute(
        "INSERT INTO model_runs(signature,roll_code,evaluation,holdout_state) VALUES (%s,%s,%s,%s)",
        (signature, roll, '{"auc": 0.93, "samples": 40}', holdout),
    )
    if ledger:
        db.execute(
            "INSERT INTO model_fit_samples(signature,sample_code,mark_code) VALUES (%s,%s,%s)",
            (signature, "ref-1", None),
        )
        for mark in used_marks:
            db.execute(
                "INSERT INTO model_fit_samples(signature,sample_code,mark_code) VALUES (%s,%s,%s)",
                (signature, f"mark-{mark}", mark),
            )


def holdout(db, signature):
    return db.one("SELECT holdout_state FROM model_runs WHERE signature=%s", (signature,))["holdout_state"]
