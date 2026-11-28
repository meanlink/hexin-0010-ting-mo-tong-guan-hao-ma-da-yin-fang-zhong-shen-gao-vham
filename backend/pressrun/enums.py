from enum import StrEnum


class Machine(StrEnum):
    A = "M-A"
    B = "M-B"


class CellState(StrEnum):
    AVAILABLE = "available"
    ISSUED = "issued"
    MARKED = "marked"
    RETAINED = "retained"
    QUARANTINE = "quarantine"
    VOID = "void"


class Verdict(StrEnum):
    ACCEPTED = "accepted"
    SCRAPPED = "scrapped"


class Disposition(StrEnum):
    RELEASE = "release"
    VOID = "void"


class SealoutReason(StrEnum):
    REGULAR = "regular"
    WRONG_ROLL = "wrong_roll"


class HoldoutState(StrEnum):
    VALID = "valid"
    INVALID = "invalid"
    UNVERIFIED = "unverified"
