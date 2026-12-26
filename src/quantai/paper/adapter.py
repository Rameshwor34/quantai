"""Broker-neutral event-source seam; intentionally offline-only."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .model import Event, Fixture


class PaperEventSource(Protocol):
    def events(self) -> tuple[Event, ...]: ...


@dataclass(frozen=True, slots=True)
class FixtureSource:
    fixture: Fixture

    def events(self) -> tuple[Event, ...]:
        return self.fixture.events


def offline_source(mode: str, fixture: Fixture) -> FixtureSource:
    if type(mode) is not str or mode != "offline-paper" or type(fixture) is not Fixture:
        raise ValueError("only the local offline-paper fixture is supported")
    return FixtureSource(fixture)
