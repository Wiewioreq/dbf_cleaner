from dataclasses import dataclass
from typing import List


@dataclass
class AnalysisResult:
    path: str
    dt_col: str
    total: int
    to_recall: List[int]
    to_remove: int
    not_marked: int
    parse_fail: int