"""Navigation contracts through real UIManager routing and synthetic SDL input."""

from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import (
    Button, CodeEditor, CollapsibleContainer, HBoxLayout, NavigationConfig,
    Radio, Select, Slider, Text, TextInput, ToggleButton, UIAction, VBoxLayout, Widget,
)


@pytest.fixture
def navigation(manager):
    manager.navigation_config = NavigationConfig(gamepad=False)
    manager.navigation_enabled = True
    yield manager
    manager.close()


@pytest.fixture
def buttons(root):
    items = [Button(str(index), pos=(20, 20 + index * 60), size=(140, 40)) for index in range(4)]
    for item in items:
        root.add_child(item)
    return items


def enable_gamepad(navigation):
    navigation.navigation_config.gamepad = True


def test_navigation_is_opt_in_and_leaves_legacy_keyboard_and_mouse_working(manager, buttons, driver):
    callback = Mock()
    buttons[0].click_bind(callback)
    driver.press_key(pygame.K_DOWN)
    assert manager.focused is None and not manager.navigation_enabled
    driver.click_widget(buttons[0])
    driver.press_key(pygame.K_RETURN)
    callback.assert_called_once()


def test_first_direction_uses_default_focus_without_activating(navigation, root, buttons, driver):
    callback = Mock()
    buttons[2].click_bind(callback)
    root.default_focus = buttons[2]
    driver.press_key(pygame.K_RETURN)
    assert navigation.focused is buttons[2]
    callback.assert_not_called()
    driver.press_key(pygame.K_RETURN)
    callback.assert_called_once()


def test_keyboard_directions_tab_reverse_and_boundary_consumption(navigation, buttons, driver):
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is buttons[0]
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is buttons[1]
    driver.press_key(pygame.K_TAB, mods=pygame.KMOD_SHIFT)
    assert navigation.focused is buttons[0]
    driver.key_down(pygame.K_UP)
    assert driver.last_consumed is True and navigation.focused is buttons[0]
    driver.key_up(pygame.K_UP)


def test_tab_order_ignores_z_order_and_decorative_labels(navigation, buttons, driver):
    buttons[2].tab_index = -1
    buttons[2].z_index = -10
    driver.press_key(pygame.K_TAB)
    assert navigation.focused is buttons[2]
    driver.press_key(pygame.K_TAB)
    assert navigation.focused is buttons[0]
    assert all(not item.text.focusable for item in buttons)


@pytest.mark.parametrize("attribute", ["visible", "enabled", "focusable"])
def test_unavailable_controls_are_skipped(navigation, buttons, driver, attribute):
    setattr(buttons[1], attribute, False)
    navigation.set_focus(buttons[0])
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is buttons[2]


@pytest.mark.parametrize("mutation", ["hidden", "disabled", "removed"])
def test_invalid_current_focus_falls_back_and_clears_press(navigation, root, buttons, driver, mutation):
    navigation.set_focus(buttons[1])
    driver.key_down(pygame.K_RETURN)
    if mutation == "hidden":
        buttons[1].visible = False
    elif mutation == "disabled":
        buttons[1].enabled = False
    else:
        root.children.remove(buttons[1])
    navigation.update(0)
    assert navigation.focused is buttons[0]
    assert not buttons[1]._navigation_pressed
    driver.key_up(pygame.K_RETURN)


def test_disabled_ancestor_excludes_whole_subtree(navigation, root, buttons, driver):
    panel = Widget((250, 20, 200, 200))
    panel.add_child(Button("Hidden ancestor"))
    root.add_child(panel)
    panel.enabled = False
    for _ in range(6):
        driver.press_key(pygame.K_TAB)
    assert navigation.focused in buttons


def test_explicit_neighbors_override_geometry_and_invalid_neighbor_falls_back(navigation, buttons, driver):
    buttons[0].navigation_neighbors[UIAction.DOWN] = buttons[3]
    navigation.set_focus(buttons[0])
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is buttons[3]
    buttons[3].enabled = False
    navigation.set_focus(buttons[0])
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is buttons[1]


def test_spatial_navigation_prefers_aligned_control(navigation, root, driver):
    start = Button(pos=(20, 20), size=(40, 30))
    diagonal = Button(pos=(70, 80), size=(40, 30))
    aligned = Button(pos=(150, 20), size=(40, 30))
    for item in (start, diagonal, aligned):
        root.add_child(item)
    navigation.set_focus(start)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is aligned


def test_wrap_is_optional(navigation, buttons, driver):
    navigation.set_focus(buttons[-1])
    driver.press_key(pygame.K_TAB)
    assert navigation.focused is buttons[-1]
    navigation.navigation_config.wrap = True
    driver.press_key(pygame.K_TAB)
    assert navigation.focused is buttons[0]
    driver.press_key(pygame.K_UP)
    assert navigation.focused is buttons[-1]


def test_accept_is_once_per_press_even_with_os_repeat(navigation, buttons, driver):
    callback = Mock()
    buttons[0].click_bind(callback)
    navigation.set_focus(buttons[0])
    driver.key_down(pygame.K_RETURN)
    driver.key_down(pygame.K_RETURN)
    driver.update(2)
    assert buttons[0]._navigation_pressed
    callback.assert_called_once()
    driver.key_up(pygame.K_RETURN)
    assert not buttons[0]._navigation_pressed
    driver.press_key(pygame.K_RETURN)
    assert callback.call_count == 2


def test_repeat_uses_delta_time_and_ignores_os_repeat(navigation, buttons, driver):
    navigation.set_focus(buttons[0])
    driver.key_down(pygame.K_DOWN)
    assert navigation.focused is buttons[1]
    driver.key_down(pygame.K_DOWN)
    driver.update(0.39)
    assert navigation.focused is buttons[1]
    driver.update(0.02)
    assert navigation.focused is buttons[2]
    driver.update(0.1)
    assert navigation.focused is buttons[3]
    driver.key_up(pygame.K_DOWN)
    navigation.set_focus(buttons[0])
    driver.update(1)
    assert navigation.focused is buttons[0]


def test_runtime_disable_cleans_input_and_callback_can_disable(navigation, buttons, driver):
    navigation.set_focus(buttons[0])
    buttons[0].click_bind(navigation.set_navigation_enabled, False)
    driver.key_down(pygame.K_RETURN)
    assert not navigation.navigation_enabled
    assert not buttons[0]._navigation_pressed
    assert not navigation.navigation_input.held
    navigation.navigation_enabled = True
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is buttons[1]


def test_window_focus_loss_stops_repeat_and_activation(navigation, buttons, driver):
    callback = Mock()
    buttons[1].click_bind(callback)
    navigation.set_focus(buttons[0])
    driver.key_down(pygame.K_DOWN)
    driver.dispatch(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    driver.update(1)
    driver.press_key(pygame.K_RETURN)
    assert navigation.focused is buttons[1]
    callback.assert_not_called()
    driver.dispatch(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
    driver.update(1)
    assert navigation.focused is buttons[1]


def test_mouse_hover_does_not_steal_navigation_focus(navigation, buttons, driver):
    navigation.set_focus(buttons[0])
    driver.hover_widget(buttons[2])
    assert navigation.focused is buttons[0] and buttons[2].hovered
    driver.click_widget(buttons[2])
    assert navigation.focused is buttons[2] and not navigation.focus_visible


def test_focus_ring_for_custom_widget_and_clip(navigation, root, surface):
    panel = Widget((20, 20, 60, 40))
    panel.clip_children = True
    button = Button("", pos=(40, 0), size=(50, 30))
    panel.add_child(button)
    root.add_child(panel)
    navigation.set_focus(button)
    surface.fill((255, 255, 255))
    navigation.draw(surface)
    assert surface.get_at((60, 20))[:3] == navigation.navigation_config.focus_color
    assert surface.get_at((85, 20))[:3] == (255, 255, 255)


def test_select_accept_cancel_and_focus_restore(navigation, root, driver):
    select = Select((20, 20, 160, 30), ["Easy", "Hard", "Expert"], default_index=1)
    callback = Mock()
    select.bind_on_option_chance(callback)
    root.add_child(select)
    navigation.set_focus(select)
    driver.press_key(pygame.K_RETURN)
    assert navigation.modal is select and navigation.focused is select.option_components[1]
    driver.press_key(pygame.K_DOWN)
    driver.press_key(pygame.K_ESCAPE)
    assert select.selected_value == "Hard" and navigation.focused is select
    callback.assert_not_called()
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    driver.press_key(pygame.K_RETURN)
    assert select.selected_value == "Expert" and navigation.modal is None
    assert navigation.focused is select
    callback.assert_called_once()


def test_nested_modals_restore_scope_and_detached_previous_focus(navigation, root, buttons, driver):
    panel = Widget((250, 20, 200, 200))
    select = Select((10, 10, 160, 30), ["One", "Two"])
    panel.add_child(select)
    root.add_child(panel)
    navigation.set_focus(buttons[1])
    navigation.push_modal(panel)
    assert navigation.focused is select
    driver.press_key(pygame.K_RETURN)
    assert navigation.modal is select
    driver.press_key(pygame.K_ESCAPE)
    assert navigation.modal is panel and navigation.focused is select
    root.children.remove(buttons[1])
    navigation.pop_modal(panel)
    assert navigation.modal is None and navigation.focused is buttons[0]


def test_slider_keyboard_adjustment_does_not_read_mouse_or_mutate_in_draw(navigation, root, driver, surface, monkeypatch):
    slider = Slider((20, 20), min_value=0, max_value=10, value=5, step=2)
    root.add_child(slider)
    callback = Mock()
    slider.change_bind(callback)
    navigation.set_focus(slider)
    monkeypatch.setattr(pygame.mouse, "get_pos", Mock(side_effect=AssertionError("Unexpected mouse read")))
    driver.press_key(pygame.K_RIGHT)
    slider.draw(surface)
    assert slider.value == 7
    callback.assert_called_once()
    driver.press_key(pygame.K_LEFT)
    assert slider.value == 5


def test_slider_edit_mode_allows_horizontal_menu_navigation(navigation, root, driver):
    row = HBoxLayout((20, 20, 400, 40), spacing=10)
    slider = Slider(size=(100, 20), value=50, navigation_edit_mode=True)
    button = Button(size=(100, 30))
    row.add_child(slider)
    row.add_child(button)
    root.add_child(row)
    navigation.set_focus(slider)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_RIGHT)
    assert slider.value == 51 and navigation.focused is slider
    driver.press_key(pygame.K_ESCAPE)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is button and not slider.editing


def test_toggle_and_radio_are_semantic_controls(navigation, root, driver):
    toggle = ToggleButton(pos=(20, 20))
    radio = Radio((20, 80, 160, 100), ["A", "B", "C"])
    root.add_child(toggle)
    root.add_child(radio)
    radio.options[1].enabled = False
    navigation.set_focus(toggle)
    driver.press_key(pygame.K_RETURN)
    assert toggle.state
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is radio
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    assert radio.highlighted_index == 2 and radio.get_value() == "A"
    driver.press_key(pygame.K_RETURN)
    assert radio.get_value() == "C"
    assert all(option not in navigation.navigation.candidates() for option in radio.options)
    driver.click_widget(radio.options[0])
    assert navigation.focused is radio and radio.get_value() == "A"


def test_text_editing_requires_accept_and_cancel_restores_text_and_undo(navigation, root, driver):
    field = TextInput((20, 20, 200, 40), initial_text="Hi", allow_multiline=False)
    root.add_child(field)
    navigation.set_focus(field)
    driver.type_text("ignored")
    assert field.get_text() == "Hi" and not field.editing
    driver.press_key(pygame.K_RETURN)
    driver.type_text(" there")
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is field and field.editing
    driver.press_key(pygame.K_ESCAPE)
    assert field.get_text() == "Hi" and not field.editing
    field.undo()
    assert field.get_text() == "Hi"
    driver.press_key(pygame.K_RETURN)
    driver.type_text("!")
    driver.press_key(pygame.K_RETURN)
    assert field.get_text() == "Hi!" and not field.editing


def test_mouse_click_enters_text_editing(navigation, root, driver):
    field = TextInput((20, 20, 200, 40), allow_multiline=False)
    root.add_child(field)
    driver.click_widget(field)
    driver.type_text("mouse")
    assert field.editing and field.get_text() == "mouse"


def test_code_editor_keeps_tab_arrows_and_multiline_enter(navigation, root, driver):
    editor = CodeEditor((20, 20, 300, 120), initial_text="a")
    root.add_child(editor)
    navigation.set_focus(editor)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_TAB)
    driver.press_key(pygame.K_RETURN)
    driver.type_text("b")
    assert editor.get_text() == "a    \nb"
    assert navigation.focused is editor and editor.editing


def test_textinput_event_mode_avoids_double_unicode_insertion(navigation, root, driver):
    navigation.navigation_config.text_input_events = True
    field = TextInput((20, 20, 200, 40), allow_multiline=False)
    root.add_child(field)
    navigation.set_focus(field)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_i, "ı")
    driver.text_input("ışık")
    assert field.get_text() == "ışık"


def test_edit_session_survives_keyboard_modal_and_supports_cancel(navigation, root, driver):
    field = TextInput((20, 20, 200, 40), initial_text="name")
    keyboard = Widget((250, 20, 200, 200))
    key = Button("x", size=(40, 30))
    keyboard.add_child(key)
    root.add_child(field)
    root.add_child(keyboard)
    sessions = []

    def open_keyboard(session):
        sessions.append(session)
        navigation.push_modal(keyboard)

    field.on_edit_requested = open_keyboard
    navigation.set_focus(field)
    driver.press_key(pygame.K_RETURN)
    session = sessions[0]
    assert navigation.modal is keyboard and session.active
    session.insert_text("x")
    session.backspace()
    session.insert_text("y")
    navigation.pop_modal(keyboard)
    assert navigation.focused is field and field.editing
    assert session.cancel()
    assert field.get_text() == "name" and not session.active
    assert not session.insert_text("stale")


def test_scroll_navigation_prepares_layout_before_first_draw(navigation, root, driver):
    layout = VBoxLayout((20, 20, 180, 90), spacing=10, scrollable=True, smooth_scroll=True)
    items = [Button(str(i), size=(130, 30)) for i in range(6)]
    for item in items:
        layout.add_child(item)
    root.add_child(layout)
    driver.press_key(pygame.K_DOWN)
    for _ in range(5):
        driver.press_key(pygame.K_DOWN)
    assert navigation.focused is items[-1]
    assert layout.get_children_clip_rect().contains(items[-1].get_navigation_rect())


def test_collapsed_children_and_fixed_clipped_controls_are_unreachable(navigation, root, driver):
    section = CollapsibleContainer((20, 20, 200, 200), collapsed=True)
    child = Button(size=(100, 30))
    section.add_child(child)
    panel = Widget((300, 20, 100, 50))
    panel.clip_children = True
    outside = Button(pos=(0, 100), size=(50, 30))
    panel.add_child(outside)
    root.add_child(section)
    root.add_child(panel)
    assert not navigation.set_focus(child)
    assert not navigation.set_focus(outside)
    navigation.set_focus(section)
    driver.press_key(pygame.K_RETURN)
    driver.update(0.2)
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is child


def test_gamepad_dpad_accept_and_joystick_duplicate_suppression(navigation, buttons, driver):
    enable_gamepad(navigation)
    callback = Mock()
    buttons[1].click_bind(callback)
    navigation.set_focus(buttons[0])
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN)
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN, False)
    assert navigation.focused is buttons[1]
    driver.controller_button(pygame.CONTROLLER_BUTTON_A)
    driver.joystick_button(0)
    driver.controller_button(pygame.CONTROLLER_BUTTON_A, False)
    callback.assert_called_once()


def test_analog_deadzone_hysteresis_repeat_and_neutral(navigation, buttons, driver):
    enable_gamepad(navigation)
    navigation.set_focus(buttons[0])
    driver.joystick_axis(1, 0.2)
    assert navigation.focused is buttons[0]
    driver.joystick_axis(1, 0.6)
    assert navigation.focused is buttons[1]
    driver.joystick_axis(1, 0.4)
    driver.update(0.41)
    assert navigation.focused is buttons[2]
    driver.joystick_axis(1, 0.2)
    driver.update(0.5)
    assert navigation.focused is buttons[2]


def test_controller_axis_range_and_hat_direction(navigation, buttons, driver):
    enable_gamepad(navigation)
    navigation.set_focus(buttons[0])
    driver.controller_axis(pygame.CONTROLLER_AXIS_LEFTY, 24000)
    assert navigation.focused is buttons[1]
    driver.controller_axis(pygame.CONTROLLER_AXIS_LEFTY, 0)
    driver.dispatch(pygame.event.Event(pygame.CONTROLLERDEVICEREMOVED, instance_id=1))
    driver.joystick_hat((0, -1), instance_id=2)
    assert navigation.focused is buttons[2]
    driver.joystick_hat((0, 0), instance_id=2)
    driver.update(1)
    assert navigation.focused is buttons[2]


def test_gamepad_owner_disconnect_and_configured_id(navigation, buttons, driver):
    enable_gamepad(navigation)
    navigation.set_focus(buttons[0])
    driver.joystick_hat((0, -1), instance_id=7)
    driver.joystick_hat((0, -1), instance_id=8)
    assert navigation.focused is buttons[1]
    driver.dispatch(pygame.event.Event(pygame.JOYDEVICEREMOVED, instance_id=7))
    driver.update(1)
    assert navigation.focused is buttons[1]
    driver.joystick_hat((0, -1), instance_id=8)
    assert navigation.focused is buttons[2]
    navigation.navigation_config.controller_id = 9
    driver.joystick_hat((0, 0), instance_id=8)
    driver.joystick_hat((0, -1), instance_id=8)
    assert navigation.focused is buttons[2]
    driver.joystick_hat((0, -1), instance_id=9)
    assert navigation.focused is buttons[3]


def test_keyboard_and_raw_joystick_remapping(navigation, buttons, driver):
    enable_gamepad(navigation)
    navigation.navigation_config.keyboard_bindings = {pygame.K_s: UIAction.DOWN}
    navigation.navigation_config.joystick_bindings = {5: UIAction.ACCEPT}
    callback = Mock()
    buttons[1].click_bind(callback)
    navigation.set_focus(buttons[0])
    driver.press_key(pygame.K_s)
    assert navigation.focused is buttons[1]
    driver.joystick_button(5)
    driver.joystick_button(5)
    callback.assert_called_once()


def test_unhandled_events_and_empty_ui_are_not_consumed(navigation):
    assert navigation.handle_event(pygame.event.Event(pygame.USEREVENT)) is False
    assert navigation.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN)) is False


def test_unhandled_cancel_reaches_application_and_generic_modal_cancel_hides(navigation, root, buttons, driver):
    navigation.set_focus(buttons[0])
    driver.key_down(pygame.K_ESCAPE)
    assert driver.last_consumed is False
    driver.key_up(pygame.K_ESCAPE)
    dialog = Widget((250, 20, 200, 100))
    dialog.add_child(Button("Close", size=(100, 30)))
    root.add_child(dialog)
    navigation.push_modal(dialog)
    driver.press_key(pygame.K_ESCAPE)
    assert not dialog.visible and navigation.modal is None
    assert navigation.focused is buttons[0]


def test_committing_session_before_keyboard_closes_does_not_restart_editing(navigation, root):
    field = TextInput((20, 20, 200, 40), initial_text="A")
    keyboard = Widget((250, 20, 200, 100))
    keyboard.add_child(Button("Done", size=(100, 30)))
    root.add_child(field)
    root.add_child(keyboard)
    navigation.set_focus(field)
    session = field.begin_edit()
    navigation.push_modal(keyboard)
    session.insert_text("B")
    session.commit()
    navigation.pop_modal(keyboard)
    assert navigation.focused is field and field.get_text() == "AB"
    assert field.edit_session is None and not field.editing


def test_disabling_navigation_closes_suspended_edit_sessions(navigation, root):
    field = TextInput((20, 20, 200, 40))
    keyboard = Widget((250, 20, 200, 100))
    keyboard.add_child(Button("Key", size=(100, 30)))
    root.add_child(field)
    root.add_child(keyboard)
    navigation.set_focus(field)
    session = field.begin_edit()
    navigation.push_modal(keyboard)
    navigation.navigation_enabled = False
    assert not session.active and field.edit_session is None
    navigation.navigation_enabled = True
    navigation.pop_modal(keyboard)
    assert not field.editing


def test_gamepad_directions_do_not_leave_text_editing(navigation, root, driver):
    enable_gamepad(navigation)
    field = TextInput((20, 20, 200, 40))
    button = Button(pos=(20, 100))
    root.add_child(field)
    root.add_child(button)
    navigation.set_focus(field)
    driver.controller_button(pygame.CONTROLLER_BUTTON_A)
    driver.controller_button(pygame.CONTROLLER_BUTTON_A, False)
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN)
    driver.update(1)
    assert navigation.focused is field and field.editing
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN, False)
    driver.controller_button(pygame.CONTROLLER_BUTTON_A)
    driver.controller_button(pygame.CONTROLLER_BUTTON_A, False)
    assert not field.editing
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN)
    assert navigation.focused is button


def test_textinput_events_update_code_editor_completions(navigation, root, driver):
    navigation.navigation_config.text_input_events = True
    editor = CodeEditor((20, 20, 300, 100))
    editor.set_autocomplete_provider(lambda text, cursor, prefix: ["from"] if prefix == "fr" else [])
    root.add_child(editor)
    navigation.set_focus(editor)
    driver.press_key(pygame.K_RETURN)
    driver.text_input("fr")
    assert editor.autocomplete_items == ["from"]


def test_source_disable_stops_held_repeats(navigation, buttons, driver):
    navigation.set_focus(buttons[0])
    driver.key_down(pygame.K_DOWN)
    navigation.navigation_config.keyboard = False
    driver.update(1)
    assert navigation.focused is buttons[1]


def test_slider_drag_preserves_grab_offset_without_drawing_and_cancels_on_focus_loss(navigation, root, driver):
    slider = Slider((20, 20), size=(200, 20), min_value=0, max_value=100, value=50)
    root.add_child(slider)
    driver.mouse_down((125, 30))  # grab five pixels right of the handle center
    driver.move_mouse((143, 30))
    driver.mouse_up((143, 30))
    assert slider.value == pytest.approx(60)
    driver.mouse_down((143, 30))
    assert slider.dragging
    driver.dispatch(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert not slider.dragging and navigation.active is None


def test_default_gamepad_initialization_preserves_key_repeat_and_other_subsystems(manager):
    pygame.key.set_repeat(500, 75)
    manager.navigation_enabled = True
    assert pygame.key.get_repeat() == (500, 75)
    manager.close()
    assert pygame.joystick.get_init() and pygame.display.get_init()


def test_device_add_events_open_controller_once_and_removal_closes_owned_handle(navigation, monkeypatch, driver):
    enable_gamepad(navigation)
    joystick = Mock()
    joystick.get_instance_id.return_value = 42
    controller = Mock()
    backend = Mock()
    backend.is_controller.return_value = True
    backend.Controller.return_value = controller
    navigation.navigation_input._controller_module = backend
    monkeypatch.setattr(pygame.joystick, "Joystick", Mock(return_value=joystick))
    driver.dispatch(pygame.event.Event(pygame.JOYDEVICEADDED, device_index=0))
    driver.dispatch(pygame.event.Event(pygame.CONTROLLERDEVICEADDED, device_index=0))
    backend.Controller.assert_called_once_with(0)
    driver.dispatch(pygame.event.Event(pygame.CONTROLLERDEVICEREMOVED, instance_id=42))
    driver.dispatch(pygame.event.Event(pygame.JOYDEVICEREMOVED, instance_id=42))
    controller.quit.assert_called_once()


def test_raw_joystick_fallback_is_closed_without_global_quit(navigation, monkeypatch, driver):
    enable_gamepad(navigation)
    joystick = Mock()
    joystick.get_instance_id.return_value = 8
    navigation.navigation_input._controller_module = None
    monkeypatch.setattr(pygame.joystick, "Joystick", Mock(return_value=joystick))
    global_quit = Mock()
    monkeypatch.setattr(pygame.joystick, "quit", global_quit)
    driver.dispatch(pygame.event.Event(pygame.JOYDEVICEADDED, device_index=0))
    navigation.close()
    joystick.init.assert_called_once()
    joystick.quit.assert_called_once()
    global_quit.assert_not_called()


@pytest.mark.parametrize("kwargs", [
    {"axis_threshold": 0.2, "axis_release_threshold": 0.3},
    {"repeat_interval": 0}, {"repeat_delay": -1}, {"repeat_interval": float("nan")},
    {"joystick_axes": (0, 0)}, {"focus_width": 0},
])
def test_invalid_navigation_configuration_is_rejected(kwargs):
    with pytest.raises(ValueError):
        NavigationConfig(**kwargs)
