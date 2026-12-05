from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pygame_widget_kit.Animation import (
    AngleAnimation, AnimationManager, Easing, PropertyAnimation,
    interpolate_angle_degrees, interpolate_value,
)


@pytest.mark.parametrize("easing", [Easing.linear, Easing.ease_in_out_quad, Easing.ease_out_cubic])
def test_easing_has_fixed_endpoints_and_is_monotonic(easing):
    values = [easing(i / 10) for i in range(11)]
    assert values[0] == 0 and values[-1] == 1
    assert values == sorted(values)


@pytest.mark.parametrize("a,b,expected", [
    (0, 10, 5), ((0, 10), (10, 30), (5, 20)),
    ([0, 10], [10, 30], [5, 20]), ("old", "new", "old"),
])
def test_interpolation_handles_numeric_sequences_and_discrete_values(a, b, expected):
    assert interpolate_value(a, b, 0.5) == expected
    assert interpolate_value(a, b, 1) == b


@pytest.mark.parametrize("shortest,expected", [(True, 360), (False, 180)])
def test_angle_interpolation_can_cross_zero_or_follow_full_path(shortest, expected):
    assert interpolate_angle_degrees(350, 10, 0.5, shortest) == expected


def test_animation_delay_callbacks_and_completion_are_deterministic():
    state = SimpleNamespace(value=0)
    start, update, complete = Mock(), Mock(), Mock()
    manager = AnimationManager()
    animation = manager.animate_attr(state, "value", 100, duration=1, delay=0.5,
                                     on_start=start, on_update=update, on_complete=complete)

    manager.update(0.25)
    assert state.value == 0 and not animation.started
    manager.update(0.5)
    assert state.value == 25
    manager.update(0.75)
    manager.update(1)

    assert state.value == 100 and animation.finished
    assert manager.animations == []
    start.assert_called_once_with()
    complete.assert_called_once_with()
    assert update.call_args.args == (1.0,)


def test_pause_resume_cancel_and_negative_delta_do_not_advance_animation():
    state = SimpleNamespace(value=0)
    manager = AnimationManager()
    animation = manager.animate_attr(state, "value", 100, duration=1)

    manager.update(-1)
    assert state.value == 0
    animation.pause()
    manager.update(1)
    assert state.value == 0
    animation.resume()
    manager.update(0.5)
    assert state.value == 50
    animation.cancel()
    manager.update(1)

    assert state.value == 50 and manager.animations == []


def test_new_attribute_animation_replaces_previous_one_and_clear_removes_it():
    state = SimpleNamespace(value=0, other=0)
    manager = AnimationManager()
    manager.animate_attr(state, "value", 100, duration=1)
    latest = manager.animate_attr(state, "value", 50, duration=1)
    manager.animate_attr(state, "other", 30, duration=1, key="other")

    manager.clear_key("other")
    manager.update(1)

    assert state.value == 50 and state.other == 0 and latest.finished
    manager.animate_attr(state, "value", 100, duration=1)
    manager.clear()
    assert manager.animations == []


def test_angle_animation_reaches_full_rotation_with_shortest_path_disabled():
    state = SimpleNamespace(angle=0)
    animation = AngleAnimation(lambda: state.angle, lambda v: setattr(state, "angle", v),
                               to_angle=360, duration=1, shortest_path=False)

    animation.update(0.25)
    assert state.angle == 90
    animation.update(0.75)
    assert state.angle == 360


def test_property_animation_samples_initial_value_at_start_after_delay():
    state = SimpleNamespace(value=5)
    animation = PropertyAnimation(lambda: state.value, lambda v: setattr(state, "value", v),
                                  to_value=30, duration=1, delay=1)
    state.value = 10

    animation.update(1.5)

    assert state.value == 20
