from unittest.mock import Mock

import pytest

from pygame_widget_kit import Button, Radio, Select, TextInput, VBoxLayout, Widget


@pytest.fixture
def select(root):
    widget = Select((20, 20, 180, 30), ["Easy", "Hard", "Expert"])
    root.add_child(widget)
    return widget


def test_select_click_opens_options_and_installs_modal(select, driver):
    assert select.selected_value == "Easy" and not select.is_open

    driver.click_widget(select)

    assert select.is_open and driver.manager.modal is select
    assert all(option.visible for option in select.option_components)


@pytest.mark.parametrize("index", [0, 1, 2])
def test_select_option_click_updates_value_label_callback_and_closes_modal(select, driver, index):
    callback = Mock()
    select.bind_on_option_chance(callback, select)
    driver.click_widget(select)

    driver.click_widget(select.option_components[index])

    assert select.selected_value == select.options[index]
    assert select.text.text_str == select.options[index]
    callback.assert_called_once_with(select)
    assert not select.is_open and driver.manager.modal is None
    assert all(not option.visible for option in select.option_components)
    assert driver.manager.active is None


def test_click_outside_select_closes_without_emitting_selection_callback(select, driver):
    callback = Mock()
    select.bind_on_option_chance(callback)
    driver.click_widget(select)

    driver.click((500, 500))

    assert not select.is_open and driver.manager.modal is None
    callback.assert_not_called()


def test_select_modal_blocks_a_widget_behind_the_options(root, select, driver):
    behind = Button("Behind", pos=(20, 50), size=(180, 30), z_index=-1)
    callback = Mock()
    behind.click_bind(callback)
    root.add_child(behind)
    driver.click_widget(select)

    driver.click((100, 65))

    callback.assert_not_called()
    assert not select.is_open


@pytest.mark.parametrize("navigation_enabled", [False, True])
@pytest.mark.parametrize("draw_through_manager", [False, True])
@pytest.mark.parametrize("overlapping_subtree", [False, True])
def test_open_select_options_draw_above_later_controls(
        root, manager, driver, navigation_enabled, draw_through_manager, overlapping_subtree):
    manager.navigation_config.gamepad = False
    manager.navigation_enabled = navigation_enabled
    layout = VBoxLayout((20, 20, 200, 180))
    select = Select((0, 0, 180, 30), ["One", "Two", "Three"])
    layout.add_child(select)
    root.add_child(layout)
    behind_color = (245, 30, 160)
    field = TextInput((0, 0, 180, 90), initial_text="Behind",
                      bg_color=behind_color, hover_color=behind_color, active_color=behind_color)
    if overlapping_subtree:
        # A higher-z sibling subtree must not paint over an active dropdown.
        panel = Widget((20, 50, 200, 100), z_index=99)
        panel.add_child(field)
        root.add_child(panel)
    else:
        layout.add_child(field)
    driver.frame(0)
    driver.click_widget(select)
    driver.frame(0)
    if draw_through_manager:
        manager.draw(driver.surface)

    for option in select.option_components:
        x, y, width, height = option.absolute_rect
        point = (x + width - 6, y + height // 2)
        assert manager.hit_test(root, point) is option
        assert driver.surface.get_at(point)[:3] == option.color

    driver.click_widget(select.option_components[1])
    driver.frame(0)
    assert select.selected_value == "Two" and not select.is_open
    assert manager.focused is not field
    assert driver.surface.get_at(point)[:3] == behind_color


def test_select_second_body_click_closes_dropdown(select, driver):
    driver.click_widget(select)

    # Use the caret region, clear of the label child.
    driver.click((185, 35))

    assert not select.is_open and driver.manager.modal is None


@pytest.mark.parametrize("attribute", ["enabled", "visible"])
def test_unavailable_select_cannot_open(select, driver, attribute):
    setattr(select, attribute, False)

    driver.click_widget(select)

    assert not select.is_open and driver.manager.modal is None
    assert driver.manager.focused is not select


def test_radio_default_and_changed_selection_have_one_selected_index(root, driver):
    radio = Radio((20, 20, 180, 100), ["A", "B", "C"], default_index=1)
    root.add_child(radio)
    assert radio.selected_index == 1 and radio.get_value() == "B"

    driver.click_widget(radio.options[2])

    assert radio.selected_index == 2 and radio.get_value() == "C"
    assert sum(option.index == radio.selected_index for option in radio.options) == 1
    driver.click_widget(radio.options[0])
    assert radio.get_value() == "A"


@pytest.mark.parametrize("attribute", ["enabled", "visible"])
def test_unavailable_radio_parent_blocks_option_selection(root, driver, attribute):
    radio = Radio((20, 20, 180, 100), ["A", "B"])
    root.add_child(radio)
    setattr(radio, attribute, False)

    driver.click_widget(radio.options[1])

    assert radio.selected_index == 0 and radio.get_value() == "A"
