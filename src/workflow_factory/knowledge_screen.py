"""What the Knowledge screen says: one row per step name (its technologies, tags and the maps it comes from), and what one step
holds technology by technology (its state, the permissions it was given with what would stop without each, why it is blocked).
Names, counts and codes only: nothing read from a screen. For a private technology the control of a permission is a handle
(see `tutor.handle`) and a failed check keeps only its kind; the step's name and the program's name are not screen content."""

from dataclasses import asdict
from pathlib import Path

from workflow_factory.consent import Consent, consents, covers, needs_consent, scope_of
from workflow_factory.desktop import plain_app
from workflow_factory.flows import flow_summaries, load_flow
from workflow_factory.maps import list_maps
from workflow_factory.steps import Status, all_tags, list_steps, step_reports
from workflow_factory.tutor import handle, is_private, private_apps

PROBLEMS = (str(Status.REJECTED), str(Status.TO_REVALIDATE))


def _problem_first(state: str) -> int:
    return PROBLEMS.index(state) if state in PROBLEMS else len(PROBLEMS)


def knowledge_rows(user_db: Path) -> list[dict]:
    """Every step name once, by name, with a line per technology it was learned for. The screen filters them with the one
    search rule (name, tags and technologies), so every row carries what that rule reads."""
    steps = list_steps(user_db, light=True)
    reports = step_reports(user_db, steps)
    private, tags = private_apps(user_db), all_tags(user_db)
    maps = {m.id: m.name for m in list_maps(user_db)}
    found: dict[str, dict] = {}
    for step, report in zip(steps, reports, strict=True):
        row = found.setdefault(step.name, {"name": step.name, "action": step.action, "key": step.key, "tags": tags.get(step.name, []),
                                           "technologies": [], "problems": 0})
        row["technologies"].append({"app": step.app, "private": is_private(user_db, step.app, private), "state": report["state"],
                                    "not_confirmed": report["not_confirmed"], "not_tried": report["not_tried"],
                                    "map": maps.get(step.map_id)})
        row["problems"] += report["state"] in PROBLEMS
    return sorted(found.values(), key=lambda row: row["name"].casefold())


def knowledge_detail(user_db: Path, factory_db: Path | None, name: str) -> dict | None:
    """One step, technology by technology: the ones with a problem first. `name` may be the handle of a private technology's
    step (what Home gives for it). None when no step has that name."""
    steps = list_steps(user_db, light=True)
    private = private_apps(user_db)
    if not any(step.name == name for step in steps):
        name = next((step.name for step in steps if is_private(user_db, step.app, private) and handle(step.app, step.name) == name), name)
    reports = step_reports(user_db, steps)
    mine = [(step, report) for step, report in zip(steps, reports, strict=True) if step.name == name]
    if not mine:
        return None
    maps = {m.id: {"id": m.id, "name": m.name, "origin": m.origin} for m in list_maps(user_db)}
    granted = consents(user_db)
    flows = [(entry, load_flow(user_db, factory_db, entry["id"])) for entry in flow_summaries(user_db, factory_db)] if granted else []
    technologies = []
    for step, report in mine:
        hidden = is_private(user_db, step.app, private)
        key = plain_app(step.app)
        technologies.append({
            "app": step.app, "private": hidden, "state": report["state"], "not_confirmed": report["not_confirmed"],
            "not_tried": report["not_tried"], "map": maps.get(step.map_id),
            "why": _why(report["why"], hidden) if report["state"] == str(Status.REJECTED) else None,
            "needs_permission": needs_consent(user_db, step), "permitted": covers(granted, step),
            "needs": {"control": handle("control", scope_of(step).control) if hidden else scope_of(step).control,
                      "action": scope_of(step).action} if needs_consent(user_db, step) else None,
            "permissions": _permissions(user_db, [s for s, _ in zip(steps, reports, strict=True) if plain_app(s.app) == key],
                                        step, granted, flows, hidden),
        })
    technologies.sort(key=lambda t: (_problem_first(t["state"]), t["app"]))
    first = mine[0][0]
    return {"name": name, "action": first.action, "key": first.key, "tags": all_tags(user_db).get(name, []), "technologies": technologies}


def _permissions(user_db: Path, of_app: list, this: object, granted: list[Consent], flows: list, hidden: bool) -> list[dict]:
    """Each permission given for this technology, the ones that cover this step first, with the steps and flows that stop
    working if it is taken back."""
    shown = (lambda *names: handle(*names)) if hidden else (lambda *names: names[-1])
    key = plain_app(this.app)
    by_name = {step.name: step for step in of_app}
    used = [(entry, {node.step for node in flow.nodes if node.kind in ("step", "loop") and plain_app(node.technology) == key})
            for entry, flow in flows if flow]
    result = []
    for consent in granted:
        if plain_app(consent.app) != key:
            continue
        needing = {n: step for n, step in by_name.items() if needs_consent(user_db, step) and covers([_as(consent, step)], step)}
        result.append({**asdict(consent), "control": consent.control if consent.control == "*" else shown("control", consent.control),
                       "for_step": covers([_as(consent, this)], this),
                       "stops": {"steps": sorted(needing),
                                 "flows": sorted(({"id": entry["id"], "title": entry["title"]} for entry, steps_used in used
                                                  if steps_used & needing.keys()), key=lambda flow: flow["id"])}})
    result.sort(key=lambda p: (not p["for_step"], p["control"], p["action"]))
    return result


def _why(why: dict | None, hidden: bool) -> dict:
    """Why a step is rejected. What a failed check expected and saw is screen content: a private technology keeps only the kind."""
    why = why or {"kind": "person"}
    return {"kind": why.get("kind")} if hidden else why


def _as(granted: Consent, step) -> Consent:
    """The consent as this step's app spells it: 'Mail' and 'mail.exe' are one app."""
    return Consent(step.app, granted.control, granted.action)
