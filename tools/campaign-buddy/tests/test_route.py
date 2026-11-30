import json
from pathlib import Path

import pytest
from poetk_campaign_buddy.route import (
    LevelNote,
    Route,
    RouteStep,
    Section,
    Step,
    load_route,
    save_route,
)
from pydantic import ValidationError

ROUTE = Route(
    name="League start",
    sections=[
        Section(
            name="Act 1",
            steps=[
                Step(zone="G1_2", notes="Find the **Mud Burrow** entrance"),
                Step(zone="G1_3", notes="- Kill the Devourer\n- Take its gem"),
            ],
        ),
        Section(
            name="Act 2",
            steps=[Step(zone="G2_1", title="Outskirts")],
        ),
    ],
    levels=[LevelNote(level=12, notes="Swap to *Lightning Arrow*")],
)


def test_steps_run_through_all_sections_in_order() -> None:
    act_1, act_2 = ROUTE.sections

    assert ROUTE.steps() == [
        RouteStep(act_1, act_1.steps[0]),
        RouteStep(act_1, act_1.steps[1]),
        RouteStep(act_2, act_2.steps[0]),
    ]


def test_minimal_route_has_no_steps_or_levels() -> None:
    route = Route.model_validate({"name": "Empty"})

    assert route.steps() == []
    assert route.levels == []


def test_step_notes_and_title_are_optional() -> None:
    step = Step.model_validate({"zone": "G1_1"})

    assert step.title is None
    assert step.notes == ""


def test_a_list_of_step_notes_becomes_a_bullet_list() -> None:
    # Routes written before notes were Markdown keep working.
    step = Step.model_validate({"zone": "G1_3", "notes": ["Kill it", "Take its gem"]})

    assert step.notes == "- Kill it\n- Take its gem"


def test_a_list_of_level_notes_becomes_a_bullet_list() -> None:
    note = LevelNote.model_validate({"level": 12, "notes": ["Swap", "Respec"]})

    assert note.notes == "- Swap\n- Respec"


@pytest.mark.parametrize(
    "data",
    [
        {"name": "Typo", "section": []},
        {"name": "Typo", "sections": [{"name": "Act 1", "step": []}]},
        {
            "name": "Typo",
            "sections": [{"name": "A", "steps": [{"zone": "G1_1", "note": []}]}],
        },
        {"name": "Typo", "levels": [{"level": 2, "text": []}]},
    ],
)
def test_unknown_keys_are_rejected(data: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Route.model_validate(data)


@pytest.mark.parametrize(
    "data",
    [
        {"name": ""},
        {"name": "No zone", "sections": [{"name": "A", "steps": [{"zone": ""}]}]},
        {"name": "No section name", "sections": [{"name": ""}]},
    ],
)
def test_names_and_zones_must_not_be_empty(data: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Route.model_validate(data)


@pytest.mark.parametrize("level", [0, 101])
def test_level_must_be_a_character_level(level: int) -> None:
    with pytest.raises(ValidationError):
        LevelNote(level=level)


def test_levels_must_be_unique() -> None:
    with pytest.raises(ValidationError, match="level 12 has more than one note"):
        Route(name="Twice", levels=[LevelNote(level=12), LevelNote(level=12)])


def test_saved_route_loads_unchanged(tmp_path: Path) -> None:
    path = tmp_path / "route.json"

    save_route(ROUTE, path)

    assert load_route(path) == ROUTE


def test_saved_route_is_indented_and_leaves_out_unset_titles(tmp_path: Path) -> None:
    path = tmp_path / "route.json"

    save_route(ROUTE, path)

    text = path.read_text(encoding="utf-8")
    first_step = json.loads(text)["sections"][0]["steps"][0]
    assert text.startswith('{\n  "name": "League start",')
    assert "title" not in first_step


def test_loading_an_invalid_route_fails(tmp_path: Path) -> None:
    path = tmp_path / "route.json"
    path.write_text('{"sections": []}', encoding="utf-8")

    with pytest.raises(ValidationError):
        load_route(path)
