from unittest.mock import Mock

import pytest

from pygame_widget_kit import Button, ToggleButton


@pytest.fixture
def button(root):
    widget = Button("Submit", pos=(20, 20), size=(180, 40))
    root.add_child(widget)
    return widget


def test_left_click_calls_callback_exactly_once_with_bound_arguments(button, driver):
    callback = Mock()
    button.click_bind(callback, "submit", button, 42)

    driver.click_widget(button)

    callback.assert_called_once_with("submit", button, 42)
    assert driver.manager.active is None and not button.active


@pytest.mark.parametrize("down,up", [
    ((300, 300), (300, 300)), ((30, 30), (300, 300)), ((300, 300), (30, 30)),
])
def test_click_requires_both_press_and_release_inside_the_button(button, driver, down, up):
    callback = Mock()
    button.click_bind(callback)

    driver.mouse_down(down)
    driver.mouse_up(up)

    callback.assert_not_called()
    assert not button.active and driver.manager.active is None


def test_right_click_does_not_invoke_left_click_callback(button, driver):
    callback = Mock()
    button.click_bind(callback)

    driver.right_click((60, 30))

    callback.assert_not_called()
    assert not button.active and driver.manager.active is None


@pytest.mark.parametrize("attribute", ["enabled", "visible"])
def test_unavailable_button_does_not_call_callback_or_take_focus(button, driver, attribute):
    callback = Mock()
    button.click_bind(callback)
    setattr(button, attribute, False)

    driver.click_widget(button)

    callback.assert_not_called()
    assert driver.manager.focused is not button


def test_button_text_child_routes_click_to_button(button, driver):
    callback = Mock()
    button.click_bind(callback)

    driver.click_widget(button.text)

    callback.assert_called_once_with()


def test_repeated_clicks_each_emit_one_callback(button, driver):
    callback = Mock()
    button.click_bind(callback)

    for _ in range(4):
        driver.click_widget(button)

    assert callback.call_count == 4


def test_toggle_initial_state_and_two_clicks_return_to_initial_value(root, driver):
    toggle = ToggleButton(pos=(20, 20))
    callback = Mock()
    toggle.bind_on_toggle(callback, toggle, "changed")
    root.add_child(toggle)
    assert toggle.get_state() is False

    driver.click_widget(toggle)
    assert toggle.get_state() is True
    callback.assert_called_once_with(toggle, "changed")
    driver.frame(0.2)
    assert toggle.knob_progress == 1
    driver.click_widget(toggle)
    driver.frame(0.2)

    assert toggle.get_state() is False and toggle.knob_progress == 0
    assert callback.call_count == 2


@pytest.mark.parametrize("attribute", ["visible", "enabled"])
def test_unavailable_toggle_preserves_state_and_suppresses_callback(root, driver, attribute):
    toggle = ToggleButton(pos=(20, 20), state=True)
    callback = Mock()
    toggle.bind_on_toggle(callback)
    root.add_child(toggle)
    setattr(toggle, attribute, False)

    driver.click_widget(toggle)

    assert toggle.get_state() is True
    callback.assert_not_called()
