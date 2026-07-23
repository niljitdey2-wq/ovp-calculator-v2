"""DataSource protocol — the one seam between "where rows come from" and everything else.

Unlike the old engine (load_sheet_data raises, the other 7 loaders silently swallow every
exception and return []), every DataSource implementation always raises DataLoadError on
failure. Whether an empty/missing table is fatal is a decision for the *repository* consuming
it, not the transport layer.
"""
from typing import Protocol


class DataSource(Protocol):
    def get_rows(self, tab_name: str) -> list[dict]:
        """Return every data row (header-keyed dict) from the given tab. Raises DataLoadError."""
        ...
