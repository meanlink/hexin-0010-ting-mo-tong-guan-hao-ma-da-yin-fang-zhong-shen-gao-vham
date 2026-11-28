from dataclasses import dataclass

FEATURES = ("glare_pct", "confidence", "offset_mm", "missing_ticks", "contrast")
DISCRETE = (False, False, False, True, False)


@dataclass(frozen=True)
class Impression:
    glare_pct: float
    confidence: float
    offset_mm: float
    missing_ticks: int
    contrast: float

    @classmethod
    def read(cls, row):
        return cls(*(row[key] for key in FEATURES))

    @property
    def vector(self):
        return tuple(getattr(self, key) for key in FEATURES)
