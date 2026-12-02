import inspect
from datetime import UTC, datetime, timedelta, timezone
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


HYDRATE_SCHEMA = runner.ManualActionSchema(
    action_id="my-action",
    parameter_schema={
        "dt": runner.ParameterSchema(runner.ParameterType.DateTime, is_mandatory=True, is_list=False),
        "list_dt": runner.ParameterSchema(runner.ParameterType.DateTime, is_mandatory=False, is_list=True),
        "str": runner.ParameterSchema(runner.ParameterType.String, is_mandatory=False, is_list=False),
        "num": runner.ParameterSchema(runner.ParameterType.Number, is_mandatory=False, is_list=False),
    },
)


def test_hydrate_manual_action_parameters_json_roundtrip():
    """DateTime parameters (per the schema) are rehydrated after a JSON roundtrip - everything else is untouched"""
    dt1 = datetime(2025, 1, 2, 3, 4, 5, 678000, tzinfo=UTC)
    dt2 = datetime(2025, 6, 7, 8, 9, 10, tzinfo=timezone(timedelta(hours=10)))
    parameters = {
        "dt": dt1,
        "list_dt": [dt1, dt2],
        "str": "2025-01-02T03:04:05Z",  # Looks like a datetime - but the schema says String
        "num": 1.5,
        "not_in_schema": "2025-01-02T03:04:05Z",
    }
    initial = runner.ManualAction(action_id="my-action", parameters=parameters)  # ty: ignore
    action = runner.ManualAction.from_json(initial.to_json())

    result = runner.hydrate_manual_action_parameters(action, HYDRATE_SCHEMA)

    assert result == parameters
    assert result["list_dt"][1].utcoffset() == timedelta(hours=10)  # ty: ignore
    assert result["str"] == "2025-01-02T03:04:05Z"
    assert result["not_in_schema"] == "2025-01-02T03:04:05Z"
    assert isinstance(action.parameters["dt"], str), "The original action should not be modified"


def test_hydrate_manual_action_parameters_already_datetime():
    dt = datetime(2025, 1, 2, tzinfo=UTC)
    action = runner.ManualAction(action_id="my-action", parameters={"dt": dt, "list_dt": [dt]})
    assert runner.hydrate_manual_action_parameters(action, HYDRATE_SCHEMA) == {"dt": dt, "list_dt": [dt]}


def test_hydrate_manual_action_parameters_missing_optional():
    action = runner.ManualAction(action_id="my-action", parameters={})
    assert runner.hydrate_manual_action_parameters(action, HYDRATE_SCHEMA) == {}


@pytest.mark.parametrize(
    "action_id, parameters",
    [
        ("other-action", {}),  # Schema mismatch
        ("my-action", {"dt": "not a datetime"}),
        ("my-action", {"dt": "2025-01-02T03:04:05"}),  # TZ naive
        ("my-action", {"dt": datetime(2025, 1, 2)}),  # TZ naive
        ("my-action", {"dt": 123}),
        ("my-action", {"dt": ["2025-01-02T03:04:05Z"]}),  # list when single expected
        ("my-action", {"list_dt": "2025-01-02T03:04:05Z"}),  # single when list expected
        ("my-action", {"list_dt": ["2025-01-02T03:04:05Z", "bad"]}),
    ],
)
def test_hydrate_manual_action_parameters_errors(action_id: str, parameters: dict):
    action = runner.ManualAction(action_id=action_id, parameters=parameters)
    with pytest.raises(ValueError):
        runner.hydrate_manual_action_parameters(action, HYDRATE_SCHEMA)
