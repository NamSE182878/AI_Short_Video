"""Registry of provider adapters, looked up by kind and id from a profile."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from shortvid.core.providers import Provider, ProviderKind

P = TypeVar("P", bound=type)


class ProviderNotFoundError(LookupError):
    pass


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[tuple[ProviderKind, str], type] = {}

    def register(self, cls: P) -> P:
        """Register a provider class. Usable as a decorator."""
        info = getattr(cls, "info", None)
        if info is None:
            raise TypeError(f"{cls.__name__} has no ProviderInfo 'info' attribute")
        key = (info.kind, info.id)
        if key in self._providers:
            raise ValueError(f"provider already registered: {info.kind}:{info.id}")
        self._providers[key] = cls
        return cls

    def get(self, kind: ProviderKind, provider_id: str) -> type:
        try:
            return self._providers[(kind, provider_id)]
        except KeyError:
            raise ProviderNotFoundError(f"no provider {kind}:{provider_id}") from None

    def create(self, kind: ProviderKind, provider_id: str, **options: object) -> Provider:
        return self.get(kind, provider_id)(**options)

    def list(self, kind: ProviderKind | None = None) -> list[type]:
        return [c for (k, _), c in self._providers.items() if kind is None or k == kind]


registry = ProviderRegistry()
"""Default global registry. Provider modules register themselves on import."""

register: Callable[[P], P] = registry.register
