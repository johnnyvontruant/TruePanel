"""``truepanel modules``: see, add and remove modules.

``add``, ``remove``, ``preset``, ``set`` and ``setup`` save only the
``modules:`` section of truepanel.yaml. TruePanel picks the change up when it
restarts.
"""

from __future__ import annotations

import json

from truepanel.config.loader import load_config
from truepanel.config.persistence import ConfigurationPersistenceError
from truepanel.config.sections import write_section

from .catalog import (
    CATALOG,
    CORE,
    DEVELOPER,
    MODULES,
    TIER_LABELS,
    TIERS,
    get_module,
    validate_catalog,
)
from .selection import (
    PRESET_LABELS,
    PRESETS,
    dependents_of,
    resolve,
    selection_for_preset,
    selection_from_config,
)

RESTART_COMMAND = "sudo systemctl restart truepanel truepanel-mission-control"


def add_module_subcommands(subcommands):
    modules = subcommands.add_parser(
        "modules",
        help="List TruePanel modules and what each one adds",
    )
    modules.add_argument(
        "--config",
        dest="modules_config",
        default="truepanel.yaml",
        help="Configuration file to read (default: truepanel.yaml)",
    )
    actions = modules.add_subparsers(dest="modules_action")

    listing = actions.add_parser("list", help="List modules and their status")
    listing.add_argument(
        "--json", action="store_true", dest="modules_json", help="Output JSON"
    )
    listing.add_argument(
        "--developer",
        action="store_true",
        dest="modules_developer",
        help="Include developer modules",
    )

    show = actions.add_parser("show", help="Describe one module")
    show.add_argument("module_id")
    show.add_argument(
        "--json", action="store_true", dest="modules_json", help="Output JSON"
    )

    actions.add_parser("validate", help="Check the module catalog")

    add = actions.add_parser("add", help="Install one or more modules")
    add.add_argument("module_ids", nargs="+")
    remove = actions.add_parser("remove", help="Remove one or more modules")
    remove.add_argument("module_ids", nargs="+")
    choose = actions.add_parser("set", help="Install exactly these modules")
    choose.add_argument("module_ids", nargs="*")
    preset = actions.add_parser("preset", help="Install a ready-made selection")
    preset.add_argument("preset_name", choices=tuple(PRESETS))
    actions.add_parser("setup", help="Choose modules from a menu")


def _status(selection, module):
    if module.id not in selection.installed:
        return "available"
    if not module.removable:
        return "core"
    return "installed"


def _list(args, selection) -> int:
    show_developer = args.modules_developer or args.modules_json
    if args.modules_json:
        payload = {
            "legacy": selection.legacy,
            "unknown": list(selection.unknown),
            "modules": [
                {
                    **module.to_dict(),
                    "status": _status(selection, module),
                    "auto_added": selection.auto_added.get(module.id),
                }
                for module in CATALOG
            ],
        }
        print(json.dumps(payload, indent=2))
        return 0

    print("TruePanel modules")
    if selection.legacy:
        print(
            "  No modules: section in the configuration yet, so every\n"
            "  feature stays installed exactly as before."
        )
    for tier in TIERS:
        if tier == "developer" and not show_developer:
            continue
        print()
        print(f"{TIER_LABELS[tier]}")
        for module in CATALOG:
            if module.tier != tier:
                continue
            status = _status(selection, module)
            mark = {"core": "[core]", "installed": "[ on ]", "available": "[    ]"}
            line = f"  {mark[status]} {module.id:<18} {module.summary}"
            reason = selection.auto_added.get(module.id)
            if reason:
                line += f" (added: {reason})"
            print(line)
    if not show_developer:
        print("\nDeveloper modules hidden; add --developer to show them.")
    for module_id in selection.unknown:
        print(f"\nIgnored unknown module in configuration: {module_id}")
    return 0


def _show(args, selection) -> int:
    try:
        module = get_module(args.module_id)
    except KeyError as error:
        print(error.args[0])
        return 2
    if args.modules_json:
        print(
            json.dumps(
                {**module.to_dict(), "status": _status(selection, module)},
                indent=2,
            )
        )
        return 0
    print(f"{module.name}  ({module.id} v{module.version})")
    print(f"Tier:   {TIER_LABELS[module.tier]}")
    print(f"Status: {_status(selection, module)}")
    print()
    print(module.description)
    for title, items in (
        ("Adds", module.adds),
        ("Requires modules", module.requires),
        ("Needs", module.needs),
    ):
        if items:
            print(f"\n{title}:")
            for item in items:
                print(f"  - {item}")
    return 0


def _check_ids(module_ids) -> list[str]:
    unknown = [m for m in module_ids if m not in MODULES]
    if unknown:
        raise ValueError(
            f"Unknown module: {', '.join(unknown)}. "
            "Run `truepanel modules list --developer` to see them all."
        )
    return list(module_ids)


def save_selection(path, before, after, *, out=print) -> int:
    """Record ``after`` in truepanel.yaml and say what changed."""
    try:
        write_section(path, "modules", after.to_config())
    except ConfigurationPersistenceError as error:
        out(f"Nothing was changed. {error}")
        return 1
    added = [m.name for m in CATALOG if m.id in after.installed - before.installed]
    removed = [m.name for m in CATALOG if m.id in before.installed - after.installed]
    for module_id, reason in after.auto_added.items():
        out(f"Also installing {MODULES[module_id].name}: {reason}.")
    if added:
        out("Added:   " + ", ".join(added))
    if removed:
        out("Removed: " + ", ".join(removed))
        out("Their code and saved data stay on disk, so adding them back is instant.")
    if not added and not removed:
        out("No features changed.")
        return 0
    out("\nRestart TruePanel to finish:\n  " + RESTART_COMMAND)
    return 0


def _pick_one_by_one(ask, out, installed) -> list[str]:
    chosen = []
    for module in CATALOG:
        if module.tier in (CORE, DEVELOPER):
            continue
        out(f"\n{module.name} ({TIER_LABELS[module.tier]})")
        out(f"  {module.summary}")
        for need in module.needs:
            out(f"  Needs: {need}")
        default = module.id in installed
        answer = ask(f"  Install it? [{'Y/n' if default else 'y/N'}] ").strip().lower()
        if (answer.startswith("y")) or (not answer and default):
            chosen.append(module.id)
    return chosen


def run_setup(path, *, ask=input, out=print) -> int:
    """The installer's menu. Leaves everything alone if input runs out."""
    before = selection_from_config(load_config(path))
    names = list(PRESETS)
    out("Which features do you want?\n")
    for number, name in enumerate(names, 1):
        out(f"  {number}. {PRESET_LABELS[name]}")
    out(f"  {len(names) + 1}. Let me pick one by one")
    out("\nYou can change this later on the Modules page or with `truepanel modules`.")
    try:
        while True:
            answer = ask(f"Choose 1-{len(names) + 1} [2]: ").strip() or "2"
            if answer.isdigit() and 1 <= int(answer) <= len(names) + 1:
                break
            out("Please type one of the numbers above.")
        if int(answer) <= len(names):
            after = selection_for_preset(names[int(answer) - 1])
        else:
            start = PRESETS["recommended"] if before.legacy else before.installed
            after = resolve(_pick_one_by_one(ask, out, start))
    except (EOFError, KeyboardInterrupt):
        out("\nNothing was changed.")
        return 0
    out("")
    return save_selection(path, before, after, out=out)


def _change(args, selection) -> int:
    action = args.modules_action
    if action == "preset":
        after = selection_for_preset(args.preset_name)
    else:
        try:
            ids = _check_ids(args.module_ids)
        except ValueError as error:
            print(error)
            return 2
        if action == "add":
            after = resolve([*selection.installed, *ids])
        elif action == "set":
            after = resolve(ids)
        else:
            core = [MODULES[m].name for m in ids if not MODULES[m].removable]
            if core:
                print(f"{', '.join(core)} is part of the core and always installed.")
                return 2
            blocked = sorted(
                {
                    MODULES[d].name
                    for m in ids
                    for d in dependents_of(m, selection.installed)
                    if d not in ids
                }
            )
            if blocked:
                print(f"Remove {', '.join(blocked)} as well: it depends on this.")
                return 2
            after = resolve(selection.installed - set(ids))
    return save_selection(args.modules_config, selection, after)


def handle_module_command(args) -> int:
    action = getattr(args, "modules_action", None) or "list"
    if action == "validate":
        problems = validate_catalog()
        for problem in problems:
            print(problem)
        print("Module catalog OK" if not problems else "Module catalog has problems")
        return 1 if problems else 0

    if action == "setup":
        return run_setup(args.modules_config)
    selection = selection_from_config(load_config(args.modules_config))
    if action in {"add", "remove", "set", "preset"}:
        return _change(args, selection)
    if action == "show":
        return _show(args, selection)
    if not hasattr(args, "modules_json"):
        args.modules_json = False
        args.modules_developer = False
    return _list(args, selection)
