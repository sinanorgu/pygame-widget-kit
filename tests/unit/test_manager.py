import pygame
import pytest

from pygame_widget_kit import Select, UIComponent, Widget
from tests.helpers.components import EventProbe


def test_hit_test_returns_none_outside_the_root(root, manager):
    assert manager.hit_test(root, (-10, -10)) is None


def test_hit_test_returns_root_on_empty_background(root, manager):
    assert manager.hit_test(root, (700, 500)) is root


@pytest.mark.parametrize("z_values,expected_index", [((1, 5), 1), ((5, 1), 0), ((0, 0), 1)])
def test_overlapping_children_use_z_order_then_latest_insertion(root, manager, z_values, expected_index):
    children = [UIComponent((20, 20, 100, 100), z_index=z) for z in z_values]
    for child in children:
        root.add_child(child)

    assert manager.hit_test(root, (50, 50)) is children[expected_index]


@pytest.mark.parametrize("attribute", ["visible", "enabled"])
def test_unavailable_child_is_not_a_hit_target(root, manager, attribute):
    child = UIComponent((20, 20, 100, 100))
    root.add_child(child)
    setattr(child, attribute, False)

    assert manager.hit_test(root, (50, 50)) is root


@pytest.mark.parametrize("attribute", ["visible", "enabled"])
@pytest.mark.parametrize("parent_type", [Widget, UIComponent])
def test_unavailable_parent_excludes_its_subtree(root, manager, attribute, parent_type):
    parent = parent_type((20, 20, 100, 100))
    child = UIComponent((5, 5, 20, 20))
    root.add_child(parent)
    parent.add_child(child)
    setattr(parent, attribute, False)

    assert manager.hit_test(root, (30, 30)) is root


@pytest.mark.parametrize("parent_type", [Widget, UIComponent])
def test_hit_testing_reaches_nested_components_of_any_public_base(root, manager, parent_type):
    parent = parent_type((30, 40, 200, 100))
    child = UIComponent((10, 10, 30, 30))
    parent.add_child(child)
    root.add_child(parent)

    assert manager.hit_test(root, (50, 60)) is child


def test_focus_transfers_and_blurs_previous_target(root, manager, driver):
    first, second = EventProbe((20, 20, 60, 40)), EventProbe((120, 20, 60, 40))
    root.add_child(first)
    root.add_child(second)

    driver.click_widget(first)
    assert first.focused
    driver.click_widget(second)

    assert not first.focused
    assert second.focused and manager.focused is second


def test_active_capture_delivers_motion_and_release_outside_target(root, manager, driver):
    child = EventProbe((20, 20, 100, 40))
    root.add_child(child)

    driver.mouse_down((30, 30))
    assert manager.active is child and child.active
    driver.move_mouse((500, 500))
    driver.mouse_up((500, 500))

    assert pygame.MOUSEMOTION in [event.type for event in child.events]
    assert child.events[-1].type == pygame.MOUSEBUTTONUP
    assert manager.active is None and not child.active
    assert child.clicks == []


def test_hover_moves_between_children_and_clears_on_exit(root, driver):
    first, second = EventProbe((20, 20, 60, 40)), EventProbe((120, 20, 60, 40))
    root.add_child(first)
    root.add_child(second)

    driver.hover_widget(first)
    assert first.hovered and not second.hovered
    driver.hover_widget(second)
    assert second.hovered and not first.hovered
    driver.move_mouse((-10, -10))

    assert not first.hovered and not second.hovered and not root.hovered


def test_keyboard_goes_only_to_focused_target(root, driver):
    first, second = EventProbe((20, 20, 60, 40)), EventProbe((120, 20, 60, 40))
    root.add_child(first)
    root.add_child(second)
    driver.click_widget(second)

    driver.press_key(pygame.K_a, "a")

    assert [event.unicode for event in second.events if event.type == pygame.KEYDOWN] == ["a"]
    assert not any(event.type == pygame.KEYDOWN for event in first.events)


def test_key_release_reaches_the_focused_component(root, driver):
    child = EventProbe((20, 20, 100, 40))
    root.add_child(child)
    driver.click_widget(child)

    driver.press_key(pygame.K_a, "a")

    assert child.events[-1].type == pygame.KEYUP


def test_modal_options_receive_hits_outside_the_select_body(root, manager, driver):
    select = Select((20, 20, 180, 30), ["one", "two"])
    root.add_child(select)
    driver.click_widget(select)

    assert manager.modal is select
    assert manager.hit_test(select, (100, 65)) is select.option_components[0]
    assert manager.hit_test(select, (700, 500)) is None


@pytest.mark.parametrize("button", [1, 3])
def test_outside_click_closes_modal_without_clicking_background(root, manager, driver, button):
    select = Select((20, 20, 180, 30), ["one", "two"])
    behind = EventProbe((300, 20, 100, 40))
    root.add_child(select)
    root.add_child(behind)
    driver.click_widget(select)

    driver.click_widget(behind, button=button)

    assert not select.is_open and manager.modal is None
    assert behind.events == [] and behind.clicks == []
