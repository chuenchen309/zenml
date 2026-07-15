#  Copyright (c) ZenML GmbH 2022. All Rights Reserved.
#
#  Licensed under the Apache License, Version 2.0 (the "License");
#  you may not use this file except in compliance with the License.
#  You may obtain a copy of the License at:
#
#       https://www.apache.org/licenses/LICENSE-2.0
#
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express
#  or implied. See the License for the specific language governing
#  permissions and limitations under the License.
"""Tests for step launcher helpers."""

from contextlib import ExitStack as does_not_raise
from types import SimpleNamespace
from uuid import uuid4

import pytest

from zenml.enums import StackComponentType, StepRuntime
from zenml.orchestrators.step_launcher import StepLauncher
from zenml.stack import Stack


def _dynamic_launcher(step_operator=None) -> StepLauncher:
    """Create a minimal launcher for dynamic runtime checks."""
    launcher = object.__new__(StepLauncher)
    launcher._snapshot = SimpleNamespace(
        is_dynamic=True,
        pipeline_configuration=SimpleNamespace(docker_settings=None),
    )
    launcher._step = SimpleNamespace(
        config=SimpleNamespace(step_operator=step_operator)
    )
    launcher._stack = SimpleNamespace(orchestrator=object())
    return launcher


def test_dynamic_orchestrator_detection_requires_isolated_runtime(
    monkeypatch,
) -> None:
    """Tests that only dynamic isolated orchestrator steps are detected."""
    monkeypatch.setattr(
        "zenml.execution.pipeline.dynamic.compilation.get_step_runtime",
        lambda **_: StepRuntime.ISOLATED,
    )

    assert _dynamic_launcher()._runs_with_dynamic_orchestrator()
    assert not _dynamic_launcher(
        step_operator="operator"
    )._runs_with_dynamic_orchestrator()

    monkeypatch.setattr(
        "zenml.execution.pipeline.dynamic.compilation.get_step_runtime",
        lambda **_: StepRuntime.INLINE,
    )

    assert not _dynamic_launcher()._runs_with_dynamic_orchestrator()


def test_step_operator_validation(local_stack, sample_step_operator):
    """Tests that the step operator gets correctly extracted and validated."""
    with pytest.raises(RuntimeError):
        local_stack.get_step_operator(name="step_operator")

    components = local_stack._components
    components[StackComponentType.STEP_OPERATOR] = [sample_step_operator]
    stack_with_step_operator = Stack.from_components_v2(
        id=uuid4(), name="", components=components
    )
    with pytest.raises(RuntimeError):
        stack_with_step_operator.get_step_operator(
            name="not_the_step_operator_name"
        )

    with does_not_raise():
        stack_with_step_operator.get_step_operator(
            name=sample_step_operator.name
        )
