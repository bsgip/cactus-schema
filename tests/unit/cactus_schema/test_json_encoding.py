import inspect
from datetime import UTC, datetime
from itertools import chain, product
from typing import Any

import pytest
from assertical.fake.generator import generate_class_instance, register_value_generator
from assertical.fixtures.generator import generator_registry_snapshot
from dataclass_wizard import JSONWizard

import cactus_schema.notification as notification
import cactus_schema.orchestrator as orchestrator
import cactus_schema.runner as runner

ALL_JSONWIZARD_MODELS = [
    t
    for (name, t) in chain(
        inspect.getmembers(runner, inspect.isclass),
        inspect.getmembers(notification, inspect.isclass),
        inspect.getmembers(orchestrator, inspect.isclass),
    )
    if issubclass(t, JSONWizard)
]


@pytest.fixture()
def assertical_overrides():
    with generator_registry_snapshot():
        register_value_generator(dict, lambda x: {})
        register_value_generator(Any, lambda x: x)
        yield


def test_ALL_JSONWIZARD_MODELS():
    assert len(ALL_JSONWIZARD_MODELS) > 10, "If this is failing - the generation of ALL_JSONWIZARD_MODELS is borked"


@pytest.mark.parametrize("t,optional_is_none", product(ALL_JSONWIZARD_MODELS, [True, False]))
def test_json_roundtrip(assertical_overrides, t: type[JSONWizard], optional_is_none: bool):
    """sanity check to ensure that all JSON models can roundtrip successfully via JSON"""
    for seed in [101, 202]:
        initial = generate_class_instance(t, seed=seed, optional_is_none=optional_is_none, generate_relationships=True)
        json = initial.to_json()
        result = t.from_json(json)
        assert initial == result


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        {"str": "abc"},
        {"str_empty": ""},
        {"str_numeric": "123"},
        {"str_float": "1.5"},
        {"str_bool": "true"},
        {"int": 123},
        {"int_zero": 0},
        {"int_negative": -456},
        {"float": 1.5},
        {"float_negative": -2.25},
        {"float_whole": 3.0},
        {"bool_true": True},
        {"bool_false": False},
        {"list_str": ["a", "b", "c"]},
        {"list_int": [1, 2, 3]},
        {"list_float": [1.5, 2.25, -3.75]},
        {"list_bool": [True, False, True]},
        {"list_empty": []},
        {
            "str": "abc",
            "int": 123,
            "float": 4.56,
            "bool": True,
            "list_str": ["x", "y"],
            "list_int": [7, 8, 9],
            "list_float": [0.1, 0.2],
            "list_bool": [False, True],
        },
    ],
)
def test_manual_action_parameters_json_roundtrip(parameters: dict):
    """Ensures ManualAction.parameters values (and their types) survive a JSON roundtrip"""
    initial = runner.ManualAction(action_id="my-action", parameters=parameters)
    json = initial.to_json()
    result = runner.ManualAction.from_json(json)

    assert result.action_id == initial.action_id
    assert result.parameters == parameters
    for key, expected in parameters.items():
        actual = result.parameters[key]
        assert type(actual) is type(expected), f"{key}: {actual!r} != {expected!r}"
        if isinstance(expected, list):
            assert [type(a) for a in actual] == [type(e) for e in expected], f"{key}: {actual!r} != {expected!r}"


def test_manual_action_parameters_datetime_serialises_as_iso_str():
    """datetime parameter values are serialised as ISO 8601 strings - they deserialise as str (it's up to the
    ParameterSchema to decide if a str should be interpreted as a datetime)"""
    dt = datetime(2025, 1, 2, 3, 4, 5, tzinfo=UTC)
    initial = runner.ManualAction(action_id="my-action", parameters={"dt": dt, "list_dt": [dt, dt]})
    result = runner.ManualAction.from_json(initial.to_json())

    assert datetime.fromisoformat(result.parameters["dt"]) == dt
    assert [datetime.fromisoformat(v) for v in result.parameters["list_dt"]] == [dt, dt]
