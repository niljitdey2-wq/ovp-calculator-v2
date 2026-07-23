"""PricingContext + load_pricing_context -- replaces ColumnMap-family global mutable state.

Every field is a fresh, immutable object built from THIS call's `source` and `deal_month`;
nothing is written to a shared class attribute anywhere in ovp_engine. Two concurrent calls to
load_pricing_context with different deal_month values (e.g. two simultaneous Windmill
invocations) produce two fully independent PricingContext instances that cannot observe or race
with each other -- the direct fix for the old ColumnMap-family concurrency hazard.

The chronological "closest prior month" resolution that ColumnMap.update_dynamic_keys existed for
is not carried over at all: Rate Card already has one explicit row per month, so
CatalogRepository.find_rate_card_entry's exact month_id match replaces it structurally.
"""
from dataclasses import dataclass

from .catalog.repository import CatalogRepository
from .core.months import MonthIndex
from .data.source import DataSource
from .data import tables
from .eligibility.combos import ComboRepository
from .eligibility.migration_matrix import MigrationMatrixRepository
from .eligibility.nonpro import NonProRepository
from .eligibility.offers import OffersRepository
from .eligibility.priority import PriorityRepository


@dataclass(frozen=True)
class PricingContext:
    deal_month: str
    month_index: MonthIndex
    catalog: CatalogRepository
    combos: ComboRepository
    matrix: MigrationMatrixRepository
    nonpro: NonProRepository
    priority: PriorityRepository
    offers: OffersRepository


def load_pricing_context(deal_month: str, source: DataSource) -> PricingContext:
    """Fetches every pricing-related tab and builds a fresh, request-scoped context."""
    month_index = MonthIndex.from_rows(source.get_rows(tables.MONTHS))
    return PricingContext(
        deal_month=deal_month,
        month_index=month_index,
        catalog=CatalogRepository(source),
        combos=ComboRepository(source),
        matrix=MigrationMatrixRepository(source),
        nonpro=NonProRepository(source),
        priority=PriorityRepository(source),
        offers=OffersRepository(source),
    )
