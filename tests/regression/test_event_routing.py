"""Verified defects; IDs below are local report IDs, not GitHub issue numbers."""

from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import Button, Select, TextInput, UIComponent, Widget
from tests.helpers.components import EventProbe


def test_disabled_button_never_fires_after_a_complete_click(root, driver):
    """BUG-01: non-Widget children bypass the enabled hit-test guard."""
    button = Button(pos=(20, 20))
    callback = Mock()
    button.click_bind(callback)
    root.add_child(button)
    button.enabled = False

    driver.click_widget(button)

    callback.assert_not_called()


@pytest.mark.parametrize("attribute", ["enabled", "visible"])
def test_button_becoming_unavailable_between_press_and_release_does_not_click(root, driver, attribute):
    """BUG-02: release uses captured target without revalidating availability."""
    button = Button(pos=(20, 20))
    callback = Mock()
    button.click_bind(callback)
    root.add_child(button)
    driver.mouse_down((100, 40))
    setattr(button, attribute, False)

    driver.mouse_up((100, 40))

    callback.assert_not_called()
    assert driver.manager.active is None and not button.active


def test_clipped_area_does_not_receive_hover_or_clicks(root, driver):
    """BUG-03: rendering clip rectangles are ignored by hit testing."""
    container = Widget((20, 20, 80, 60))
    container.clip_children = True
    child = EventProbe((60, 10, 100, 30))
    container.add_child(child)
    root.add_child(container)
    driver.frame(0)

    driver.click((150, 45))

    assert not child.hovered and child.clicks == []


def test_first_click_in_existing_text_places_caret_before_typing(root, driver):
    """BUG-04: manager calls handle_event before the first on_focus."""
    field = TextInput((20, 20, 300, 80), initial_text="world", font_type=None)
    root.add_child(field)

    driver.click((26, 26 + field.font.get_height() // 2))
    driver.type_text("Hello ")

    assert field.get_text() == "Hello world"


def test_first_mouse_press_can_select_text_before_input_has_focus(root, driver):
    """BUG-04: first-focus mousedown must establish the drag selection anchor."""
    field = TextInput((20, 20, 300, 80), initial_text="abcd", font_type=None)
    root.add_child(field)
    y = 26 + field.font.get_height() // 2

    driver.drag((26, y), (26 + field.font.size("ab")[0], y))

    assert field.get_selected_text() == "ab"


def test_open_modal_blocks_keyboard_from_previously_focused_background_input(root, driver):
    """BUG-05: KEYDOWN currently ignores the active modal boundary."""
    field = TextInput((300, 20, 250, 80))
    select = Select((20, 20, 180, 30), ["one", "two"])
    root.add_child(field)
    root.add_child(select)
    driver.click_widget(field)
    driver.type_text("before")
    select.open()

    driver.type_text("leaked")

    assert field.get_text() == "before"


def test_modal_with_nested_widget_does_not_recurse_into_its_own_children_forever(root, driver):
    """BUG-06: modal children replace children at every hit-test recursion level."""
    modal = Widget((20, 20, 200, 100))
    nested = Widget((5, 5, 180, 80))
    child = EventProbe((5, 5, 50, 30))
    nested.add_child(child)
    modal.add_child(nested)
    root.add_child(modal)
    driver.manager.modal = modal

    driver.click((40, 40))

    assert len(child.clicks) == 1


def test_keyboard_release_is_delivered_after_press(root, driver):
    """BUG-07: custom components must be able to end held-key state."""
    child = EventProbe((20, 20, 100, 40))
    root.add_child(child)
    driver.click_widget(child)

    driver.press_key(pygame.K_SPACE)

    assert [event.type for event in child.events if event.type in (pygame.KEYDOWN, pygame.KEYUP)] == [
        pygame.KEYDOWN, pygame.KEYUP,
    ]


def test_generic_component_tree_routes_clicks_to_the_nested_leaf(root, driver):
    """BUG-08: tree recursion must not depend on inheriting Widget specifically."""
    parent = UIComponent((20, 20, 200, 100))
    leaf = EventProbe((10, 10, 50, 30))
    parent.add_child(leaf)
    root.add_child(parent)

    driver.click((40, 40))

    assert len(leaf.clicks) == 1


@pytest.mark.parametrize("attribute", ["visible", "enabled"])
def test_unavailable_ancestor_blocks_keyboard_in_previously_focused_descendant(root, driver, attribute):
    """BUG-09: focused child keeps receiving keys after its ancestor is hidden/disabled."""
    parent = Widget((20, 20, 300, 100))
    field = TextInput((10, 10, 200, 60))
    parent.add_child(field)
    root.add_child(parent)
    driver.click_widget(field)
    driver.type_text("before")
    setattr(parent, attribute, False)

    driver.type_text("after")

    assert field.get_text() == "before"


@pytest.mark.parametrize("pos", [(20, 35), (70, 20)])
def test_click_on_visible_top_or_left_edge_is_not_lost(root, driver, pos):
    """BUG-14: strict inequalities omit visible top/left boundary pixels."""
    button = Button(pos=(20, 20), size=(100, 30))
    callback = Mock()
    button.click_bind(callback)
    root.add_child(button)

    driver.click(pos)

    callback.assert_called_once_with()


@pytest.mark.parametrize("key,expected", [(pygame.K_HOME, "Xabcd"), (pygame.K_END, "abcdX")])
def test_home_or_end_changes_where_the_next_character_is_inserted(root, driver, key, expected):
    """BUG-15: Home/End key events currently have no navigation branch."""
    field = TextInput((20, 20, 300, 80))
    root.add_child(field)
    driver.click_widget(field)
    driver.type_text("abcd")
    driver.press_key(pygame.K_LEFT)

    driver.press_key(key)
    driver.type_text("X")

    assert field.get_text() == expected
