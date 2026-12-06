"""Logic computation with Universal Tracker's TrackerCore, headless, in a dedicated process.

Only uses what a classic tracker has: the slot's `slot_data` (sent by the server on Connect),
the player's own yaml (optional), the items received and the missing locations.
Never reads a spoiler, multidata or generation zip.

The functions here run inside the worker process (see engine.py). `SlotLogic` is also used
directly by the tests.
"""
from __future__ import annotations

import contextlib
import gc
import hashlib
import json
import logging
import os
import re
import tempfile
import time
import traceback
from pathlib import Path
from collections.abc import Mapping
from typing import Any

from .. import apenv

log = logging.getLogger("multitracker.logic")

EXPLAIN_BUDGET = 5.0  # seconds per update to work out what blocks the hinted locations
GOAL_BUDGET = 20.0  # seconds to work out what the slot lacks for its victory (op goal_needs, once per new item)
MAX_ALTERNATIVES = 8  # "or" items shown for one item the victory needs
# Worlds that build only part of their item pool under Universal Tracker: what is still to come is unknown, so no
# goal needs (D41). Lego Star Wars leaves out the characters drawn at random by the real generation, and its minikits;
# Spirit Tracks rebuilds its pool from draws and options slot_data does not give back (its Tracks items, rabbits).
PARTIAL_UT_POOL = {"Lego Star Wars: The Complete Saga", "Spirit Tracks"}
# ... and those whose item pool depends on an option slot_data lacks: goal needs only with the player's yaml.
# ULTRAKILL: unlock_type (levels or layers) decides which unlock items exist.
POOL_NEEDS_YAML = {"ULTRAKILL"}

_ap_ready = False


def setup_ap() -> None:
    """Import Archipelago and its worlds (once per process)."""
    global _ap_ready
    if _ap_ready:
        return
    apenv.setup()
    os.chdir(apenv.AP_DIR)  # AP resolves host.yaml, Players/ etc. relative to its own folder
    with world_loading_summary():
        import worlds  # noqa: F401  (registers every world, custom ones included)
    _ap_ready = True


WORLD_NOT_LOADED = re.compile(r"Could not load world WorldSource\(([^,)]+)")
NO_MANIFEST = re.compile(r"Invalid or missing manifest file for .*?([^/\\]+)\.apworld")
MANIFEST_NOTES = ("compatible_version - This might be", "There is no item named 'archipelago.json'")


@contextlib.contextmanager
def world_loading_summary():
    """Archipelago logs a traceback for every core world whose dependencies are not installed here and
    warnings for apworlds without a manifest: hundreds of harmless lines at each worker start. Log one
    summary line instead (with the names), and pass every other message through."""
    root = logging.getLogger()
    records: list[logging.LogRecord] = []

    class Collect(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    saved = root.handlers[:]
    root.handlers = [Collect()]
    try:
        yield
    finally:
        root.handlers = saved
        not_loaded, no_manifest = [], []
        for record in records:
            message = record.getMessage()
            if (m := WORLD_NOT_LOADED.search(message)):
                not_loaded.append(m.group(1))
            elif (m := NO_MANIFEST.search(message)):
                no_manifest.append(m.group(1))
            elif not message.startswith(MANIFEST_NOTES):
                root.handle(record)
        if not_loaded or no_manifest:
            log.warning("Archipelago worlds: %d not loaded (missing dependencies): %s; "
                        "%d apworlds without manifest (AP 0.7 warning, harmless on 0.6.7): %s",
                        len(not_loaded), ", ".join(sorted(not_loaded)) or "-",
                        len(no_manifest), ", ".join(sorted(no_manifest)) or "-")


YAML_NEEDED = ("il faut le yaml du joueur pour ce jeu : importe-le dans la page Configuration et choisis-le pour "
               "ce slot")


def yaml_missing(path) -> str:
    return (f"le yaml de ce slot est introuvable ({Path(path).name}) : importe-le à nouveau dans la page "
            "Configuration")


class LogicUnavailable(Exception):
    """Logic cannot be computed for this slot (no yaml for a world that needs one, UT disabled...)."""


def adapter_refusal(gen_error: str) -> str | None:
    """Universal Tracker catches what an adapter raises during the generation and keeps only the traceback:
    the message of the last LogicUnavailable in it, if any."""
    refused = [line.split("LogicUnavailable: ", 1)[1] for line in gen_error.splitlines() if "LogicUnavailable: " in line]
    return refused[-1].strip() if refused else None


def _yaml_documents(text: str) -> list[dict[str, Any]]:
    import yaml
    return [d for d in yaml.safe_load_all(text) if isinstance(d, dict)]


def _is_random(value: Any) -> bool:
    """A yaml option value that is rolled at generation time (so possibly not what the seed got)."""
    if isinstance(value, str):
        return value.strip().lower().startswith("random")
    if isinstance(value, dict) and value:
        weighted = [k for k, w in value.items() if isinstance(w, (int, float)) and w > 0]
        if len(weighted) == len(value):  # a weights table, not a plain dict option
            return len(weighted) > 1 or any(_is_random(k) for k in weighted)
    return False


def _accepted_value(option_names: set[str] | Mapping[str, type], option: str,
                    real: bool | int | str) -> bool | int | str | None:
    """The slot_data value as the option's yaml accepts it, or None when it does not.

    Some worlds put a choice's display name in slot_data ("theory of everything" for Geometry Dash's
    starting_level), which the yaml parser rejects: try the option key form too.
    """
    option_cls = option_names.get(option) if isinstance(option_names, Mapping) else None
    if option_cls is None or not hasattr(option_cls, "from_any"):
        return real
    candidates = [real]
    if isinstance(real, str):
        candidates.append(real.strip().lower().replace(" ", "_"))
    for value in candidates:
        try:
            option_cls.from_any(value)
        except Exception:  # noqa: BLE001 - KeyError, ValueError, OptionError... depending on the option
            continue
        return value
    return None


def prepare_player_yaml(yaml_path: Path, slot_name: str, game: str, out_dir: Path,
                        slot_data: dict[str, Any] | None = None,
                        option_names: set[str] | Mapping[str, type] | None = None,
                        goal: Mapping[str, Any] | None = None) -> tuple[Path, list[str]]:
    """Copy the player's yaml for this game into out_dir, with `name` forced to the slot name.

    A yaml file may hold several documents (one per game): keep the one for this game.
    Options left to chance in the yaml (`random`, weights) are replaced by the value the seed really
    got when the world puts it in slot_data under the option's name. Returns (path, options still random).
    With option classes (`option_names` as a mapping), the slot_data value must be one the option accepts.
    """
    import yaml
    docs = _yaml_documents(yaml_path.read_text(encoding="utf-8-sig"))
    if not docs:
        raise LogicUnavailable(f"yaml vide ou invalide : {yaml_path.name}")

    def game_of(doc: dict[str, Any]) -> list[str]:
        g = doc.get("game")
        if isinstance(g, dict):
            return [k for k, w in g.items() if w]
        return [g] if g else []

    matching = [d for d in docs if game in game_of(d)] or (docs if len(docs) == 1 else [])
    if not matching:
        raise LogicUnavailable(f"aucun document du yaml {yaml_path.name} ne concerne {game}")
    doc = dict(matching[0])
    doc["name"] = slot_name
    if isinstance(doc.get("game"), dict):  # weighted game choice: pin the slot's actual game
        doc["game"] = game
    still_random: list[str] = []
    section = doc.get(game)
    if isinstance(section, dict):
        section = dict(section)
        for option, value in section.items():
            if option == "progression_balancing" or not _is_random(value):
                continue
            real = (slot_data or {}).get(option)
            if option in (option_names or set()) and isinstance(real, (bool, int, str)):
                real = _accepted_value(option_names, option, real)
            else:
                real = None
            if real is None:
                still_random.append(option)
            else:
                section[option] = real
    if goal:
        section = dict(section) if isinstance(section, dict) else {}
        applied = apply_goal(section, goal, option_names)
        still_random = [o for o in still_random if o not in applied]
    if isinstance(section, dict):
        doc[game] = section
    out = out_dir / "player.yaml"
    out.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return out, still_random


# Worlds that can regenerate from slot_data alone, but whose slot_data misses options that change the
# logic: when the player's yaml is configured, regenerate from it with slot_data applied on top.
YAML_PLUS_SLOT_DATA = {"Ori and the Will of the Wisps", "Satisfactory", "ULTRAKILL"}
# ... and among them, those whose slot_data alone gives a wrong logic (Satisfactory: building placements).
YAML_REQUIRED = {"Satisfactory"}


class SlotLogic:
    """One slot's regenerated world, kept between updates."""

    def __init__(self, slot_name: str, game: str, team: int, slot: int, slot_data: dict[str, Any],
                 yaml_path: Path | None, location_ids: set[int] | None = None,
                 room_checksum: str | None = None, start_items: list[int] | None = None,
                 goal: dict[str, Any] | None = None) -> None:
        setup_ap()
        import worlds
        from worlds.AutoWorld import AutoWorldRegister
        from worlds.tracker.TrackerCore import TrackerCore

        self.slot_name, self.game, self.team, self.slot = slot_name, game, team, slot
        self.location_ids = set(location_ids or ())
        self.random_options: list[str] = []
        self._pool_cache = None
        self._blockers_cache: tuple[tuple, dict[int, dict[str, Any]]] | None = None
        # state of the last update while the victory was out of logic (with the items it had), for goal_needs
        self._goal_basis: tuple[Any, Any] | None = None
        self._goal_needs_cache: tuple[tuple, dict[str, Any]] | None = None
        world_cls = AutoWorldRegister.world_types.get(game)
        from ..user_apworlds import user_games
        imported = game in user_games()  # D27: each user imports this apworld from their own Archipelago
        if world_cls is None:
            raise LogicUnavailable(f"apworld non installé pour « {game} »" + (
                " : importe-le depuis ton Archipelago (page Configuration, bloc « Apworlds de ton Archipelago »)"
                if imported else ""))
        if getattr(world_cls, "disable_ut", False):
            raise LogicUnavailable("l'auteur de l'apworld a désactivé Universal Tracker pour ce jeu")
        local_checksum = worlds.network_data_package["games"].get(game, {}).get("checksum")
        if room_checksum is not None and room_checksum != local_checksum:  # D12 (None: caller does not check)
            raise LogicUnavailable("la room utilise une autre version de l'apworld que celle installée ici : "
                                   "logique désactivée pour ne pas se tromper" + (
                                       " (apworld importé de ton Archipelago : importe la version avec laquelle "
                                       "la room a été générée)" if imported else "") if room_checksum else
                                   "la room n'indique pas la version de ce jeu : logique désactivée")

        core = TrackerCore(logging.getLogger(f"ut.{slot_name}"), False, False)
        # TrackerCore caches multiworlds per slot_data at class level: keep the cache per slot.
        core.cached_multiworlds = []
        core.cached_slot_data = []
        core.set_slot_params(game, slot, slot_name, team)
        started = time.perf_counter()
        from .adapters import regeneration_patch
        start_names = [world_cls.item_id_to_name[code] for code in start_items or ()
                       if code in world_cls.item_id_to_name]
        pushed: list = []
        with regeneration_patch(game, world_cls, slot_data, set(location_ids or ()), start_names), \
                recording_precollected(pushed):
            self._regenerate(core, world_cls, slot_name, game, slot_data, yaml_path, goal or {})
        if core.multiworld is None or core.player_id is None:
            refused = adapter_refusal(core.gen_error or "")
            if refused:
                raise LogicUnavailable(refused)
            tail = (core.gen_error or "").strip().splitlines()[-1:] or ["raison inconnue"]
            raise RuntimeError(f"régénération du monde impossible : {tail[0][:300]}")
        self.core = core
        # Items the world itself gives at start (taken out of its pool: KH Birth by Sleep's starting worlds, The Wind
        # Waker HD's first sword): Universal Tracker drops them from precollected_items (the server sends the real
        # ones, with location -2). Part of the slot's items all the same, for what is still to come (D41).
        self.world_start = [item for mw, item in pushed if mw is core.multiworld and item.player == core.player_id
                            and item.code is not None]
        self.init_seconds = round(time.perf_counter() - started, 2)
        from .adapters import logic_note
        self.note = logic_note(game, core.multiworld.worlds[core.player_id])
        # Locations the server lists for the slot but the regenerated world does not have: the world was built
        # with other options than the room's (typically the yaml of another generation). Its logic misses them.
        own = {loc.address for loc in core.multiworld.get_locations(core.player_id) if isinstance(loc.address, int)}
        foreign = set(location_ids or ()) - own
        self.foreign_locations = len(foreign)
        if foreign:
            names = sorted(world_cls.location_id_to_name.get(i, str(i)) for i in foreign)
            log.warning("%s: %d locations of the slot are not in the regenerated world (mode %s): %s",
                        slot_name, len(foreign), self.mode, ", ".join(names[:10]) + (" ..." if len(names) > 10 else ""))

    def _regenerate(self, core, world_cls, slot_name: str, game: str, slot_data: dict[str, Any],
                    yaml_path: Path | None, goal: dict[str, Any]) -> None:
        options = dict(world_cls.options_dataclass.type_hints)
        if game in YAML_PLUS_SLOT_DATA and yaml_path is not None and Path(yaml_path).is_file() \
                and getattr(world_cls, "ut_can_gen_without_yaml", False):
            # UT's slot_data-only path writes an empty yaml (all defaults) then applies slot_data on top:
            # give it the player's yaml instead, for the options slot_data lacks.
            def write_player_yaml(game_name: str, player_name: str, tempdir: str) -> None:
                _, self.random_options = prepare_player_yaml(
                    Path(yaml_path), player_name, game_name, Path(tempdir), slot_data, options, goal)
            core.write_empty_yaml = write_player_yaml
            core.initalize_tracker_core(world_cls, slot_data)
            self.mode = "yaml+slot_data"
            return
        if game in YAML_REQUIRED:
            raise LogicUnavailable(YAML_NEEDED if yaml_path is None else yaml_missing(yaml_path))
        if getattr(world_cls, "ut_can_gen_without_yaml", False):
            if goal:  # UT's empty yaml, with the goal chosen by hand (slot_data still wins where it has the option)
                def write_goal_yaml(game_name: str, player_name: str, tempdir: str) -> None:
                    import yaml
                    section: dict[str, Any] = {}
                    apply_goal(section, goal, options)
                    Path(tempdir, "yamlless_yaml.yaml").write_text(
                        yaml.safe_dump({"name": player_name, "game": game_name, game_name: section},
                                       allow_unicode=True), encoding="utf-8")
                core.write_empty_yaml = write_goal_yaml
            core.initalize_tracker_core(world_cls, slot_data)
            self.mode = "slot_data"
        elif yaml_path is not None:
            if not Path(yaml_path).is_file():
                raise LogicUnavailable(yaml_missing(yaml_path))
            with tempfile.TemporaryDirectory(prefix="mt-yaml-") as tmp:
                _, self.random_options = prepare_player_yaml(
                    Path(yaml_path), slot_name, game, Path(tmp), slot_data, options, goal)
                core.player_id = 1
                core.run_generator(None, tmp)  # single-player regeneration from the yaml
                if core.multiworld is not None:
                    core.regen_slots(core.get_current_world(), slot_data, tmp)  # interpret_slot_data hook
            self.mode = "yaml"
        else:
            raise LogicUnavailable(YAML_NEEDED)

    def in_logic(self, items: list[dict[str, Any]], missing: set[int],
                 explain: set[int] | None = None, placed: dict[int, int] | None = None) -> dict[str, Any]:
        """Locations of `missing` reachable with `items`, and what blocks the unreachable ones of `explain`
        (`placed`: item id of the slot hinted at a location, which cannot unlock it).

        Same sweep as UT's `updateTracker`, with one difference: each received item gets the exact
        classification the server sent (NetworkItem.flags). UT only ORs the flags onto the default
        classification of `create_item`, so items the generator demoted to filler (e.g. Celeste's
        excess Strawberries) would still count as progression and over-estimate the logic.
        Items without a real location (start inventory, server cheats) carry no flags: for those the
        world's default classification is kept.
        """
        from BaseClasses import CollectionState, ItemClassification
        core = self.core
        mw, pid = core.multiworld, core.player_id
        world = mw.worlds[pid]
        state = CollectionState(mw, core.enforce_deferred_connections != _deferred_disabled())
        unknown, errors, received, start = [], [], [], []
        own_locations = mw.regions.location_cache[pid]
        for net in items:
            code = int(net["item"])
            if code <= 0:
                continue
            name = world.item_id_to_name.get(code)
            if name is None:
                unknown.append(code)
                continue
            try:
                item = mw.create_item(name, pid)
            except Exception:
                errors.append(f"item {name} ne peut pas être créé")
                continue
            loc_id, sender = int(net.get("location", -1)), int(net.get("player", 0))
            if loc_id > 0 and sender == self.slot:
                loc_name = world.location_id_to_name.get(loc_id)
                if loc_name in own_locations:
                    item.location = mw.get_location(loc_name, pid)
            flags = int(net.get("flags", 0))
            if loc_id < 0:
                # Start inventory (-2) and server-given items (-1) are sent with flags 0 whatever the
                # item is: keep the world's own classification for them (like UT does).
                item.classification |= flags
            else:
                item.classification = exact_classification(item.classification, flags, ItemClassification)
            received.append(item)
            if loc_id == -2:
                start.append(item)
        if unknown:
            raise RuntimeError(f"datapackage incohérent avec l'apworld installé ({len(unknown)} items inconnus)")
        from .adapters import adjust_received
        adjust_received(world.game, world, received, start)
        for item in received:
            state.collect(item, True)
        from .adapters import adjust_state
        adjust_state(world.game, world, state, self.location_ids - missing)
        state.sweep_for_advancements(locations=[loc for loc in mw.get_locations(pid) if not loc.address])
        reachable_locations = [loc for loc in mw.get_reachable_locations(state, pid)
                               if isinstance(loc.address, int) and loc.address in missing]
        reachable = sorted({loc.address for loc in reachable_locations})
        regions = {int(loc.address): plain_name(loc.parent_region.name) for loc in reachable_locations
                   if loc.parent_region is not None}
        result = {"in_logic": reachable, "regions": regions, "errors": errors[:5],
                  "goal_in_logic": self.goal_in_logic(state, missing)}
        self._goal_basis = (state, self._counted(received, start), received, start) \
            if result["goal_in_logic"] is False else None
        if explain:
            done = set(reachable)
            targets = [loc for loc in mw.get_locations(pid)
                       if isinstance(loc.address, int) and loc.address in explain and loc.address in missing
                       and loc.address not in done]
            if targets:
                own = {loc: world.item_id_to_name[item] for loc, item in (placed or {}).items()
                       if item in world.item_id_to_name}
                result["blockers"] = self.blockers(state, received, targets, start, own)
        return result

    def goal_in_logic(self, state, missing: set[int]) -> bool | None:
        """Go mode: the slot can reach its victory with what it has (None: the world does not say what it is).

        The location that wins the game when the completion condition cannot say it (`victory_location`:
        GOAL_LOCATIONS, VICTORY_ITEMS), else the world's completion condition.
        """
        mw, pid = self.core.multiworld, self.core.player_id
        condition = mw.completion_condition.get(pid)
        try:
            location = victory_location(mw, pid)
            if location is not None:
                if isinstance(location.address, int) and location.address not in missing:
                    return True  # already checked
                return bool(location.can_reach(state))
            if condition is not None and has_real_completion(condition):
                return bool(condition(state))
        except Exception:  # noqa: BLE001 - a broken rule must not break the slot's logic
            log.warning("goal condition failed for %s: %s", self.slot_name, traceback.format_exc())
        return None

    def _pool_known(self) -> bool:
        """The regenerated world has its items. Plants vs. Zombies skips create_items under Universal Tracker: no item
        at all, what is still to come is unknown. (Fewer items than locations is no sign: Powerwash Simulator leaves
        most of its filler to its pre_fill, which Universal Tracker does not run.)"""
        if getattr(self, "_pool_known_cache", None) is None:
            mw, pid = self.core.multiworld, self.core.player_id
            self._pool_known_cache = any(i.player == pid for i in mw.itempool) or any(
                loc.item is not None and loc.address is not None for loc in mw.get_locations(pid))
            if not self._pool_known_cache:
                log.info("%s: no item in the regenerated world, no goal needs", self.slot_name)
        return self._pool_known_cache

    def _extra_items(self, extra, received: list, start: list) -> list:
        """Items still to come, created for a trial, as if received after `received`: through the same per-game fix
        as received items (Stardew Valley: the received progression items counter of each copy, by its rank)."""
        mw, pid = self.core.multiworld, self.core.player_id
        new = [mw.create_item(name, pid) for name, count in extra.items() for _ in range(count)]
        if new:
            from .adapters import adjust_received
            world = mw.worlds[pid]
            adjust_received(world.game, world, list(received) + new, start)
        return new

    def _counted(self, received: list, start: list):
        world = self.core.multiworld.worlds[self.core.player_id]
        option = getattr(getattr(world, "options", None), "start_inventory", None)
        return counted(received, start, getattr(option, "value", None) or {})

    def _pool(self):
        """Progression items of the slot's world (item pool and items placed by the world itself), by the name their
        id has in the datapackage: the name received items get. Cookie Clicker gives "Unlock Bank" and
        "Progressive Bank" the same id (the datapackage keeps the latter): by the item's own name, the received
        copies were never taken off the pool.
        Also the items the world keeps for its own pre-fill (`get_pre_fill_items`): Universal Tracker stops after
        generate_basic, so they are neither in the pool nor placed. Phantom Hourglass keeps its boss metals there (the
        victory needs them all), as do worlds that confine keys to their dungeons."""
        from collections import Counter
        if self._pool_cache is None:
            mw, pid = self.core.multiworld, self.core.player_id
            world = mw.worlds[pid]
            names = world.item_id_to_name
            items = [i for i in mw.itempool if i.player == pid]
            items += [loc.item for loc in mw.get_locations(pid) if loc.item is not None and loc.address is not None
                      and loc.item.player == pid]
            try:
                pre_fill = list(world.get_pre_fill_items())
            except Exception:  # noqa: BLE001 - a world's hook must not break the slot's logic
                log.warning("get_pre_fill_items failed for %s: %s", self.slot_name, traceback.format_exc())
                pre_fill = []
            items += getattr(self, "world_start", [])
            seen = {id(i) for i in items}
            items += [i for i in pre_fill if id(i) not in seen and i.player == pid]
            self._pool_cache = Counter(names.get(i.code, i.name) for i in items if i.code is not None and i.advancement)
        return self._pool_cache

    def blockers(self, state, received: list, targets: list, start: list | None = None,
                 placed: dict[int, str] | None = None) -> dict[int, dict[str, Any]]:
        """What the slot lacks to reach each of `targets` (unreachable locations), among the items still to come.
        One copy of the item hinted at a target (`placed`, an item of the slot itself) is not to come for that target:
        it is behind it (Pokemon Black and White: the Quake Badge at Icirrus Gym, reached without it from the east).

        `single`: any one of `items` is enough. `set`: all of `items` ([name, count]) together, a minimal set
        (nothing in it can be dropped, counts as low as they go). `many`: not worked out within EXPLAIN_BUDGET.
        `none`: out of logic even with every item still to come. Derived from the world's rules and item pool,
        like the logic itself: nothing about where the items are.
        """
        from collections import Counter
        have = self._counted(received, start or [])
        placed = placed or {}
        key = (tuple(sorted(have.items())), tuple(sorted(int(t.address) for t in targets)),
               tuple(sorted(placed.items())))
        if self._blockers_cache is not None and self._blockers_cache[0] == key:
            return self._blockers_cache[1]
        mw, pid = self.core.multiworld, self.core.player_id
        events = [loc for loc in mw.get_locations(pid) if not loc.address]
        deadline = time.perf_counter() + EXPLAIN_BUDGET
        to_come = self._pool() - have
        names = sorted(to_come)

        def reach(loc, extra: Counter) -> bool:
            trial = fresh_copy(state, pid)
            for item in self._extra_items(extra, received, start or []):
                trial.collect(item, True)
            trial.sweep_for_advancements(locations=events)
            return loc.can_reach(trial)

        out: dict[int, dict[str, Any]] = {}
        singles: dict[int, list[str]] = {int(t.address): [] for t in targets}
        finished = True
        for name in names:  # one sweep per item, for every target at once
            if time.perf_counter() > deadline:
                finished = False
                break
            trial = fresh_copy(state, pid)
            for item in self._extra_items(Counter({name: 1}), received, start or []):
                trial.collect(item, True)
            trial.sweep_for_advancements(locations=events)
            for loc in targets:
                if (to_come[name] > 1 or placed.get(int(loc.address)) != name) and loc.can_reach(trial):
                    singles[int(loc.address)].append(name)
        for loc in targets:
            address = int(loc.address)
            pool = to_come - Counter({placed[address]: 1}) if address in placed else to_come
            if singles[address]:
                out[address] = {"kind": "single", "items": singles[address]}
            elif not finished:
                out[address] = {"kind": "many"}
            elif not reach(loc, pool):
                out[address] = {"kind": "none"}
            else:
                out[address] = self._minimal_set(loc, pool, reach, deadline)
        self._blockers_cache = (key, out)
        return out

    @staticmethod
    def _minimal_set(loc, to_come, reach, deadline: float) -> dict[str, Any]:
        """Drop every item the location does not need, then lower the counts (binary search)."""
        need = to_come.copy()
        for name in sorted(to_come):
            if time.perf_counter() > deadline:
                return {"kind": "many"}
            trial = need.copy()
            del trial[name]
            if reach(loc, trial):
                need = trial
        for name in sorted(need):
            low, high = 1, need[name]
            while low < high:
                if time.perf_counter() > deadline:
                    return {"kind": "many"}
                mid = (low + high) // 2
                trial = need.copy()
                trial[name] = mid
                if reach(loc, trial):
                    high = mid
                else:
                    low = mid + 1
            need[name] = high
        return {"kind": "set", "items": [[name, count] for name, count in sorted(need.items())]}

    def _won(self, state) -> bool:
        """The victory with `state` (the same test as goal_in_logic, for an unchecked victory)."""
        mw, pid = self.core.multiworld, self.core.player_id
        location = victory_location(mw, pid)
        if location is not None:
            return bool(location.can_reach(state))
        return bool(mw.completion_condition[pid](state))

    def goal_needs(self, budget: float = GOAL_BUDGET) -> dict[str, Any] | None:
        """What the slot lacks for its victory, among the items still to come (None: the victory is in logic, or the
        world does not say what it is). Derived from the world's rules and item pool, like the logic: nothing about
        where the items are.

        `set`: items [{name, count, or: [{name, count}]}] that together make the victory reachable, nothing in it can be
        dropped; `or` lists items that can replace one of them (the cheapest of two greedy passes is kept, the other
        gives the alternatives; a lone item is tried against every other one). `many`: not worked out within the
        budget. `none`: out of logic even with every item still to come.
        """
        from collections import Counter
        if self._goal_basis is None or self.game in PARTIAL_UT_POOL or not self._pool_known() or (
                self.game in POOL_NEEDS_YAML and getattr(self, "mode", "") == "slot_data"):
            return None
        state, have, received, start = self._goal_basis
        pool = self._pool()
        key = tuple(sorted((name, count) for name, count in have.items() if name in pool))
        if self._goal_needs_cache is not None and self._goal_needs_cache[0] == key:
            return self._goal_needs_cache[1]
        mw, pid = self.core.multiworld, self.core.player_id
        events = [loc for loc in mw.get_locations(pid) if not loc.address]
        deadline = time.perf_counter() + budget
        to_come = pool - have

        def won(extra: Counter) -> bool:
            trial = fresh_copy(state, pid)
            for item in self._extra_items(extra, received, start):
                trial.collect(item, True)
            trial.sweep_for_advancements(locations=events)
            return self._won(trial)

        try:
            if not won(to_come):
                out: dict[str, Any] = {"kind": "none"}
            else:
                out = self._goal_set(won, to_come, deadline)
        except Exception:  # noqa: BLE001 - a broken rule must not break the slot's logic
            log.warning("goal needs failed for %s: %s", self.slot_name, traceback.format_exc())
            return None
        self._goal_needs_cache = (key, out)
        return out

    @staticmethod
    def _shrink(won, need, order: list[str], deadline: float):
        """Drop what the victory does not need, by halves then smaller chunks (most items of a pool are not needed:
        far fewer sweeps than one per item), then lower the counts. None when the budget runs out."""
        need = need.copy()
        pending = [name for name in order if name in need]
        size = max(1, len(pending) // 2)
        while pending:
            kept = []
            for start in range(0, len(pending), size):
                if time.perf_counter() > deadline:
                    return None
                chunk = pending[start:start + size]
                trial = need.copy()
                for name in chunk:
                    del trial[name]
                if won(trial):
                    need = trial
                else:
                    kept += chunk
            if size == 1:
                break
            pending, size = kept, max(1, size // 2)
        for name in sorted(need):
            low, high = 1, need[name]
            while low < high:
                if time.perf_counter() > deadline:
                    return None
                mid = (low + high) // 2
                trial = need.copy()
                trial[name] = mid
                if won(trial):
                    high = mid
                else:
                    low = mid + 1
            need[name] = high
        return need

    @staticmethod
    def _goal_set(won, to_come, deadline: float) -> dict[str, Any]:
        names = sorted(to_come)
        first = SlotLogic._shrink(won, to_come, names, deadline)
        if first is None:
            return {"kind": "many"}
        second = SlotLogic._shrink(won, to_come, names[::-1], deadline)
        best, other = first, second
        if second is not None and (sum(second.values()), len(second)) < (sum(first.values()), len(first)):
            best, other = second, first
        alternatives: dict[str, list[dict[str, Any]]] = {name: [] for name in best}
        complete = second is not None
        if len(best) == 1 and sum(best.values()) == 1:  # one item left: which others would do as well
            candidates = [name for name in names if name not in best]
        else:  # what the other pass took instead
            candidates = sorted(set(other or ()) - set(best))
        for name in sorted(best):
            for alt in candidates:
                if len(alternatives[name]) >= MAX_ALTERNATIVES:
                    break
                if time.perf_counter() > deadline:
                    complete = False
                    break
                trial = best.copy()
                del trial[name]
                trial[alt] = (other or {}).get(alt, 1)
                if won(trial):
                    alternatives[name].append({"name": alt, "count": trial[alt]})
        items = [{"name": name, "count": count, "or": alternatives[name]} for name, count in sorted(best.items())]
        return {"kind": "set", "items": items, "complete": complete}


def fresh_copy(state, player: int):
    """A copy of `state` that works out the player's reachable regions again from the start. The copy keeps the regions
    found with fewer items and only extends them; a world that misses indirect conditions (AEMinecraft: entrances that
    depend on reaching another region) then keeps entrances blocked that the added items open, depending on the order
    the regions are explored in (its victory looked out of reach with every item still to come)."""
    trial = state.copy()
    trial.reachable_regions[player] = set()
    trial.blocked_connections[player] = set()
    trial.stale[player] = True
    return trial


@contextlib.contextmanager
def recording_precollected(pushed: list):
    """Record (multiworld, item) for each item a world pushes to precollected_items during the regeneration."""
    from BaseClasses import MultiWorld
    original = MultiWorld.push_precollected

    def push_precollected(multiworld, item):
        pushed.append((multiworld, item))
        return original(multiworld, item)

    MultiWorld.push_precollected = push_precollected
    try:
        yield
    finally:
        MultiWorld.push_precollected = original


def counted(received: list, start: list, option_start: Mapping[str, int] | None = None):
    """The received items to take off the slot's items (what is left is still to come), by name: the progression
    ones. Not the copies a world demoted to filler (Celeste's excess Strawberries, with the server's flags). The start
    inventory (location -2) counts too (the world's own start items are in the slot's items, see `world_start`),
    except the copies of the yaml's `start_inventory`: added by the generator on top of the world's items."""
    from collections import Counter
    starting = {id(i) for i in start}
    extra = Counter(dict(option_start or {}))
    out = Counter()
    for i in received:
        if not i.advancement:
            continue
        if id(i) in starting and extra[i.name] > 0:
            extra[i.name] -= 1
            continue
        out[i.name] += 1
    return out


# Worlds without a completion condition (the client sends the goal itself): the location that wins the game.
GOAL_LOCATIONS = {"Fall Guys": "Win a Final Round"}
# Worlds whose victory item is locked on a real check (not an event): the sweep never collects it, so the completion
# condition stays false until that check is done. Go mode is that check being in logic. Haste: the goal shard's boss.
VICTORY_ITEMS = {"Haste": "A New Future"}


def victory_location(multiworld, player: int):
    """The location that wins the game for go mode, when it is not the completion condition (None otherwise)."""
    game = multiworld.game[player]
    name = GOAL_LOCATIONS.get(game)
    if name:
        return multiworld.get_location(name, player) if name in multiworld.regions.location_cache[player] else None
    item = VICTORY_ITEMS.get(game)
    if item:
        return next((loc for loc in multiworld.get_locations(player)
                     if loc.item is not None and loc.item.player == player and loc.item.name == item), None)
    world = multiworld.worlds[player]
    if not hasattr(world, "_mt_victory_location"):
        world._mt_victory_location = locked_victory_location(multiworld, player)
    return world._mt_victory_location


def locked_victory_location(multiworld, player: int):
    """The real check of the player that holds, locked, an item that wins the game on its own (KH Birth by Sleep's
    "Victory" on the final boss, Ratchet & Clank 3's "Biobliterator Defeated!"): the completion condition only becomes
    true once that check is done and its item received, so go mode is that check being in logic (as VICTORY_ITEMS,
    found from the world itself). None when there is no such check, or when the condition needs nothing."""
    from BaseClasses import CollectionState
    condition = multiworld.completion_condition.get(player)
    if condition is None or not has_real_completion(condition):
        return None
    events = [loc for loc in multiworld.get_locations(player) if loc.address is None]
    candidates = [loc for loc in multiworld.get_locations(player)
                  if isinstance(loc.address, int) and loc.locked and loc.item is not None
                  and loc.item.player == player and loc.item.advancement]
    if not candidates:
        return None
    try:
        empty = CollectionState(multiworld)
        empty.sweep_for_advancements(locations=events)
        if condition(empty):
            return None
        for loc in candidates:
            state = CollectionState(multiworld)
            state.collect(loc.item, True)
            state.sweep_for_advancements(locations=events)
            if condition(state):
                return loc
    except Exception:  # noqa: BLE001 - an odd world must not break its logic
        log.warning("victory location of %s: %s", multiworld.player_name[player], traceback.format_exc())
    return None


# Options that choose the victory of a game ("conditions de victoire" of the Configuration page, D34).
GOAL_OPTION_NAME = re.compile(r"goal|victory|completion|win_?con|ending", re.IGNORECASE)
NOT_GOAL_OPTION_NAME = re.compile(r"location|method", re.IGNORECASE)  # how the goal's checks are handled


def goal_options_of(world_cls) -> list[dict[str, Any]]:
    """The Choice options of a world that choose its victory: [{"option", "display", "choices": [keys]}]."""
    from Options import Choice
    out = []
    for name, cls in world_cls.options_dataclass.type_hints.items():
        if not GOAL_OPTION_NAME.search(name) or NOT_GOAL_OPTION_NAME.search(name) \
                or not isinstance(cls, type) or not issubclass(cls, Choice):
            continue
        choices = [key for key, _ in sorted(cls.options.items(), key=lambda kv: kv[1]) if not key.startswith("random")]
        if len(choices) > 1:
            out.append({"option": name, "display": str(getattr(cls, "display_name", name) or name),
                        "choices": choices})
    return out


def apply_goal(section: dict[str, Any], goal: Mapping[str, Any] | None, option_names) -> list[str]:
    """Put the goal chosen by hand (D34) in a yaml section; the values the option rejects are left out."""
    applied = []
    for option, value in (goal or {}).items():
        accepted = _accepted_value(option_names or {}, option, value) if option in (option_names or {}) else None
        if accepted is not None:
            section[option] = accepted
            applied.append(option)
    return applied


def has_real_completion(condition) -> bool:
    """False for the `lambda state: True` that MultiWorld sets for every player before the world sets its own."""
    code = getattr(condition, "__code__", None)
    return not (code is not None and code.co_name == "<lambda>" and code.co_filename.endswith("BaseClasses.py"))


def plain_name(name: Any) -> str:
    """A region name as a plain str: some worlds use str enums (AEMinecraft's MCRegion), which the app
    process could not unpickle (it does not import `worlds`)."""
    from enum import Enum
    return str(name.value) if isinstance(name, Enum) else str(name)


NETWORK_FLAGS = 0b111  # progression | useful | trap: what NetworkItem.flags carries


def exact_classification(default, flags: int, cls):
    """Classification of a received item from the server's flags.

    The network bits (progression/useful/trap) come from the server; the extra bits of the
    world's default classification (skip_balancing, deprioritized...) are kept only for items
    that really are progression.
    """
    extra = int(default) & ~NETWORK_FLAGS if flags & cls.progression else 0
    return cls(flags & NETWORK_FLAGS | extra)


def _deferred_disabled():
    from worlds.tracker import DeferredEntranceMode
    return DeferredEntranceMode.disabled


def start_items(req: dict[str, Any]) -> list[int]:
    """The slot's start inventory (items received from location -2), for the adapters that need it."""
    from .adapters import needs_start_items
    if not needs_start_items(req["game"]):
        return []
    return sorted(int(net["item"]) for net in req.get("items", []) if int(net.get("location", 0)) == -2)


def request_key(req: dict[str, Any]) -> str:
    """What makes a regenerated world reusable: same slot, game, slot_data, yaml content (and start
    inventory for the games whose adapter replays it)."""
    yaml_digest = ""
    if req.get("yaml"):
        try:
            yaml_digest = hashlib.sha256(Path(req["yaml"]).read_bytes()).hexdigest()
        except OSError:
            yaml_digest = "missing"
    payload = json.dumps([req.get("seed_name"), req["game"], req["team"], req["slot"], req.get("slot_data"),
                          yaml_digest, req.get("checksum"), start_items(req), req.get("goal") or {}],
                         sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


class Worker:
    """Request handler living in the worker process. One SlotLogic per slot name."""

    def __init__(self) -> None:
        self.slots: dict[str, tuple[str, SlotLogic | Exception]] = {}

    def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        if req.get("op") == "ping":
            setup_ap()
            return {"state": "ok"}
        if req.get("op") == "checksums":  # versions of the loaded worlds (imported apworlds, D27)
            setup_ap()
            import worlds
            packages = worlds.network_data_package["games"]
            return {"state": "ok", "checksums": {g: packages.get(g, {}).get("checksum") for g in req.get("games", [])}}
        if req.get("op") == "goal_options":  # victory conditions to choose from (Configuration, D34)
            setup_ap()
            from worlds.AutoWorld import AutoWorldRegister
            options = {}
            for game in req.get("games", []):
                world_cls = AutoWorldRegister.world_types.get(game)
                try:
                    options[game] = goal_options_of(world_cls) if world_cls is not None else []
                except Exception:  # noqa: BLE001 - one odd world must not hide the others
                    log.warning("goal options of %s: %s", game, traceback.format_exc())
                    options[game] = []
            return {"state": "ok", "options": options}
        if req.get("op") == "goal_needs":  # what the victory lacks, from the slot's last update (D41)
            cached = self.slots.get(req["slot_name"])
            logic = cached[1] if cached is not None else None
            if not isinstance(logic, SlotLogic):
                return {"state": "ok", "needs": None}
            return {"state": "ok", "needs": logic.goal_needs(float(req.get("budget", GOAL_BUDGET)))}
        if req.get("op") == "forget":
            if self.slots.pop(req["slot_name"], None) is not None:
                gc.collect()  # regenerated multiworlds are cyclic
            return {"state": "ok"}
        name = req["slot_name"]
        key = request_key(req)
        cached = self.slots.get(name)
        if cached is None or cached[0] != key:
            try:
                logic: SlotLogic | Exception = SlotLogic(
                    name, req["game"], req["team"], req["slot"], req.get("slot_data") or {},
                    Path(req["yaml"]) if req.get("yaml") else None,
                    set(req.get("missing", [])) | set(req.get("checked", [])), req.get("checksum"),
                    start_items(req), req.get("goal") or None)
            except LogicUnavailable as exc:
                logic = LogicUnavailable(str(exc))  # no traceback: it would keep the half-built world alive
            except Exception as exc:
                log.warning("logic init failed for %s: %s", name, traceback.format_exc())
                logic = RuntimeError(f"{type(exc).__name__}: {exc}")
            had_previous = cached is not None
            self.slots[name] = (key, logic)
            if had_previous:
                del cached
                gc.collect()  # regenerated multiworlds are cyclic: free the replaced one now
        logic = self.slots[name][1]
        if isinstance(logic, LogicUnavailable):
            return {"state": "unavailable", "message": str(logic)}
        if isinstance(logic, Exception):
            return {"state": "error", "message": str(logic)[:400]}
        try:
            result = logic.in_logic(req.get("items", []), set(req.get("missing", [])), set(req.get("explain", [])),
                                    {int(loc): int(item) for loc, item in (req.get("placed") or {}).items()})
        except Exception as exc:
            log.warning("logic update failed for %s: %s", name, traceback.format_exc())
            return {"state": "error", "message": f"{type(exc).__name__}: {exc}"[:400]}
        if logic.foreign_locations:
            result["errors"] = [f"{logic.foreign_locations} locations du slot manquent au monde recalculé : le yaml ne "
                                f"correspond sans doute pas à cette room, logique sous-estimée"] + result.get("errors", [])
        if logic.random_options:
            result["errors"] = [f"options aléatoires dans le yaml, logique peut-être approximative : "
                                f"{', '.join(logic.random_options[:5])}"] + result.get("errors", [])
        return {"state": "ok", "mode": logic.mode, "note": logic.note, **result}


def worker_main(conn) -> None:
    """Entry point of the worker process: answer requests from the pipe until None is received."""
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s logic-worker %(levelname)s %(message)s")
    worker = Worker()
    while True:
        try:
            req = conn.recv()
        except (EOFError, OSError):
            break
        if req is None:
            break
        try:
            res = worker.handle(req)
        except BaseException as exc:  # never let the worker die on a bad request
            res = {"state": "error", "message": f"{type(exc).__name__}: {exc}"[:400]}
        conn.send(res)


