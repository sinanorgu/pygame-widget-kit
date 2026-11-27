from unittest.mock import Mock

import pytest

from pygame_widget_kit import Button, Radio, Select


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
