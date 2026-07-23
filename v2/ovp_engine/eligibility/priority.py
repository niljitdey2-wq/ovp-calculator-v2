"""IM Star/Preferred priority-rank lookup -- replaces the `get_priority` closure that used to
live inside price_order."""
from dataclasses import dataclass

from ..core.parsing import clean_str, parse_num
from ..data.source import DataSource
from ..data import tables

DEFAULT_RANK = 9999


@dataclass(frozen=True)
class PriorityEntry:
    service_name: str
    priority_rank: int


class PriorityRepository:
    def __init__(self, source: DataSource):
        self._by_service: dict[str, int] = {}
        for row in source.get_rows(tables.PRIORITY):
            svc = clean_str(row.get("service_name"))
            if not svc:
                continue
            rank = parse_num(row.get("priority_rank"))
            self._by_service[svc.casefold()] = int(rank) if rank is not None else DEFAULT_RANK

    def get_rank(self, service_name: str) -> int:
        """Missing services default to lowest priority (evaluated last), matching the old code."""
        return self._by_service.get(clean_str(service_name).casefold(), DEFAULT_RANK)
