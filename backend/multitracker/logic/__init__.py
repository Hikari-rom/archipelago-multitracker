"""Logic engine interface: which missing locations are in logic with the items received so far."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class LogicRequest:
    slot_name: str
    game: str
    team: int
    slot: int
    slot_data: dict[str, Any]
    yaml: Path | None
    items: list[dict[str, Any]]  # NetworkItem dicts (item, location, player, flags)
    missing: set[int]
    checked: set[int]
    seed_name: str | None = None
    checksum: str | None = None  # datapackage checksum of the game in the room (RoomInfo); "" = unknown, None = no check
    explain: set[int] = field(default_factory=set)  # locations (hinted ones) to say what blocks, when out of logic
    # location id -> item id of the slot itself hinted there: left out of what could unlock that location
    placed: dict[int, int] = field(default_factory=dict)
    goal: dict[str, Any] = field(default_factory=dict)  # victory chosen by hand: {option: value} (D34)


@dataclass
class LogicResult:
    # ok: computed · unavailable: no logic for this game/slot · pending: not computed yet · error: failed
    state: str
    in_logic: list[int] = field(default_factory=list)
    message: str | None = None
    # the logic is knowingly late for this slot (never early): why, for the player (adapters.LOGIC_NOTES)
    note: str | None = None
    regions: dict[int, str] = field(default_factory=dict)  # location id -> region name (when known)
    # location id (of LogicRequest.explain, out of logic) -> {"kind": single|set|many|none, "items": ...}
    blockers: dict[int, dict[str, Any]] = field(default_factory=dict)
    # go mode: the victory is reachable with the items received (None: the world does not say what its victory is)
    goal_in_logic: bool | None = None
    computed_at: float = field(default_factory=time.time)
    seconds: float | None = None

    def to_json(self) -> dict[str, Any]:
        return {"state": self.state, "count": len(self.in_logic), "message": self.message, "note": self.note,
                "goal_in_logic": self.goal_in_logic, "computed_at": self.computed_at, "seconds": self.seconds}


class LogicEngine:
    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    async def compute(self, request: LogicRequest) -> LogicResult:
        raise NotImplementedError

    async def forget(self, slot_name: str) -> None:
        """Free what the engine keeps for a slot (its regenerated world)."""

    async def goal_needs(self, slot_name: str) -> dict[str, Any] | None:
        """What the slot lacks for its victory, from its last computation (None: in logic, unknown, no worker)."""
        return None

    async def goal_options(self, games: list[str]) -> dict[str, list[dict[str, Any]]] | None:
        """Options choosing the victory of each game (D34); None when unknown (no worker)."""
        return None

    async def checksums(self, games: list[str]) -> dict[str, str | None] | None:
        """Local datapackage checksum of each game (None: world not loaded); None when unknown (no worker)."""
        return None


class NullLogicEngine(LogicEngine):
    """No logic at all: every slot is "Logique indisponible"."""

    async def compute(self, request: LogicRequest) -> LogicResult:
        return LogicResult("unavailable", message="Moteur de logique désactivé")
