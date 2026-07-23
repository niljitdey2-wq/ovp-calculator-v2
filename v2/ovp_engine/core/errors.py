"""Shared exception types used across ovp_engine."""


class DataLoadError(RuntimeError):
    """Raised by a DataSource when a tab's rows cannot be fetched/parsed."""


class ValidationError(ValueError):
    """Raised for malformed input (e.g. an unrecognized DealInput field) or a failed order validation."""
