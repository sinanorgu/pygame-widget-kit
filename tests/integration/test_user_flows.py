from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import Button, HBoxLayout, Select, Slider, TextInput, VBoxLayout, Widget


def test_typing_then_submit_passes_current_input_text_to_callback(root, driver):
    field = TextInput((20, 20, 260, 50))
    submit = Button("Submit", pos=(300, 20), size=(160, 50))
    callback = Mock()
    submit.click_bind(lambda: callback(field.get_value()))
    root.add_child(field)
    root.add_child(submit)

    driver.click_widget(field)
    driver.type_text("Hello World")
    driver.click_widget(submit)

    callback.assert_called_once_with("Hello World")
    assert not field.focused and driver.manager.focused is submit


def test_focus_transfer_routes_typing_only_to_the_current_input(root, driver):
    first, second = TextInput((20, 20, 200, 40)), TextInput((250, 20, 200, 40))
    root.add_child(first)
    root.add_child(second)

    driver.click_widget(first)
    driver.type_text("first")
    driver.click_widget(second)
    driver.type_text("second")
    driver.click_widget(first)
    driver.type_text("!")

    assert first.get_text() == "first!" and second.get_text() == "second"
    assert first.focused and not second.focused


def test_modal_outside_click_dismisses_then_a_new_click_activates_background(root, driver):
    select = Select((20, 20, 180, 30), ["a", "b"])
    button = Button("Other", pos=(300, 20))
    callback = Mock()
    button.click_bind(callback)
    root.add_child(select)
    root.add_child(button)

    driver.click_widget(select)
    driver.click_widget(button)
    callback.assert_not_called()
    assert driver.manager.modal is None and not select.is_open
    driver.click_widget(button)

    callback.assert_called_once_with()


def test_highest_z_index_button_receives_the_overlapping_click(root, driver):
    top = Button("Top", pos=(20, 20), z_index=5)
    bottom = Button("Bottom", pos=(20, 20), z_index=1)
    top_callback, bottom_callback = Mock(), Mock()
    top.click_bind(top_callback)
    bottom.click_bind(bottom_callback)
    root.add_child(top)
    root.add_child(bottom)

    driver.click((100, 40))

    top_callback.assert_called_once_with()
    bottom_callback.assert_not_called()


def test_nested_layout_click_uses_recomputed_absolute_coordinates(root, driver):
    outer = VBoxLayout((70, 80, 400, 300), padding=10)
    row = HBoxLayout((0, 0, 300, 70), padding=5, spacing=10)
    button = Button("Nested", size=(120, 40))
    callback = Mock()
    button.click_bind(callback)
    outer.add_child(row)
    row.add_child(button)
    root.add_child(outer)
    driver.frame(0)
    assert button.absolute_rect == (85, 95, 120, 40)

    driver.click((145, 115))

    callback.assert_called_once_with()


def test_scrolled_layout_child_receives_click_at_its_new_position(root, driver):
    layout = VBoxLayout((20, 20, 220, 100), scrollable=True, show_scrollbar=False)
    buttons = [Button(str(i), size=(180, 40)) for i in range(5)]
    callbacks = [Mock() for _ in buttons]
    for button, callback in zip(buttons, callbacks):
        button.click_bind(callback)
        layout.add_child(button)
    root.add_child(layout)
    driver.frame(0)

    driver.scroll(-2, pos=(100, 50))
    driver.frame(0)
    assert buttons[2].absolute_rect[1] == 36
    driver.click((100, 56))

    callbacks[2].assert_called_once_with()
    assert sum(callback.call_count for callback in callbacks) == 1


@pytest.mark.parametrize("pos,expected_clicks", [((120, 45), 1), ((170, 45), 0), ((210, 45), 0)])
def test_only_visible_parts_of_clipped_child_receive_clicks(root, driver, pos, expected_clicks):
    container = Widget((20, 20, 120, 60))
    container.clip_children = True
    button = Button("Clipped", pos=(80, 10), size=(100, 30))
    callback = Mock()
    button.click_bind(callback)
    container.add_child(button)
    root.add_child(container)
    driver.frame(0)

    # The button extends to x=200, but only x=100..139 is visible.
    driver.click(pos)

    assert callback.call_count == expected_clicks
    if expected_clicks:
        callback.assert_called_once_with()
    else:
        assert driver.manager.focused is not button


def test_callback_changes_another_widgets_state_and_event_eligibility(root, driver):
    toggle = Button("Disable target", pos=(20, 20))
    target = Button("Target", pos=(260, 20))
    callback = Mock()
    target.click_bind(callback)
    toggle.click_bind(lambda: setattr(target, "enabled", False))
    root.add_child(toggle)
    root.add_child(target)

    driver.click_widget(toggle)
    assert not target.enabled
    driver.click_widget(target)

    callback.assert_not_called()


def test_slider_keeps_capture_outside_bounds_without_clicking_other_widgets(root, driver):
    slider = Slider(pos=(20, 20), size=(200, 20))
    button = Button("Other", pos=(300, 100))
    callback = Mock()
    button.click_bind(callback)
    root.add_child(slider)
    root.add_child(button)

    driver.mouse_down((30, 30))
    driver.frame(0)
    driver.move_mouse((350, 120))
    driver.frame(0.016)
    assert driver.manager.active is slider and slider.get_value() == 100
    driver.mouse_up((350, 120))
    driver.frame(0)

    callback.assert_not_called()
    assert driver.manager.active is None and not slider.dragging


def test_nested_scroll_routes_wheel_to_nearest_scrollable_ancestor(root, driver):
    outer = VBoxLayout((20, 20, 250, 150), scrollable=True, show_scrollbar=False)
    inner = VBoxLayout((0, 0, 200, 80), scrollable=True, show_scrollbar=False)
    inner_buttons = [Button(str(i), size=(150, 40)) for i in range(4)]
    for button in inner_buttons:
        inner.add_child(button)
    outer.add_child(inner)
    outer.add_child(Button("Outer", size=(150, 150)))
    root.add_child(outer)
    driver.frame(0)
    outer_before = inner.absolute_rect

    driver.scroll(-1, pos=(80, 40))
    driver.frame(0)

    assert inner.absolute_rect == outer_before
    assert inner_buttons[0].absolute_rect[1] == -12


def test_copy_between_inputs_uses_shared_test_clipboard(root, driver):
    first, second = TextInput((20, 20, 200, 40)), TextInput((250, 20, 200, 40))
    root.add_child(first)
    root.add_child(second)

    driver.click_widget(first)
    driver.type_text("transfer")
    driver.press_key(pygame.K_a, mods=pygame.KMOD_CTRL)
    driver.press_key(pygame.K_c, mods=pygame.KMOD_CTRL)
    driver.click_widget(second)
    driver.press_key(pygame.K_v, mods=pygame.KMOD_CTRL)

    assert first.get_text() == "transfer" and second.get_text() == "transfer"
