"""Registry of pluggable algorithms."""

from typing import Dict, Type, Iterable

from backend.algorithms import strategies  # noqa: F401
from backend.algorithms.base import Algorithm

_ALGORITHMS: Dict[str, Type[Algorithm]] = {}


def register_algorithm(cls: Type[Algorithm]) -> Type[Algorithm]:
    _ALGORITHMS[cls.name] = cls
    return cls


def get_algorithms() -> Iterable[Algorithm]:
    return [cls() for cls in _ALGORITHMS.values()]
