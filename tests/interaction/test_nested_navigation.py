"""Predictable traversal through sections, rows and scrollable columns."""

from types import SimpleNamespace
from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import (
    Button, CollapsibleContainer, HBoxLayout, NavigationConfig, Radio, Select, Slider,
    Text, TextInput, UIAction, VBoxLayout, Widget,
)


@pytest.fixture
def navigation(manager):
    manager.navigation_config = NavigationConfig(gamepad=False)
    manager.navigation_enabled = True
    yield manager
    manager.close()


def section(title, collapsed=False):
    return CollapsibleContainer((0, 0, 270, 200), title=title, padding=8,
                                spacing=6, header_height=28, collapsed=collapsed,
                                show_body_when_collapsed=False)


@pytest.fixture
def menu(root, navigation):
    page = HBoxLayout((20, 20, 740, 540), spacing=20)
    left = VBoxLayout((0, 0, 320, 500), spacing=10, scrollable=True)
    right = VBoxLayout((0, 0, 320, 500), spacing=10, scrollable=True)
    first = section("Inputs")
    field = TextInput((0, 0, 230, 32), allow_multiline=False)
    button = Button("Set label", size=(120, 32))
    first.add_child(Text("Decorative label"))
    first.add_child(field)
    first.add_child(button)
    closed = section("Closed", collapsed=True)
    closed.add_child(Button("Not reachable", size=(120, 32)))
    last = section("Last")
    last_button = Button("Last control", size=(120, 32))
    last.add_child(last_button)
    other = section("Other column")
    other.add_child(Button("Other control", size=(120, 32)))
    for item in (first, closed, last):
        left.add_child(item)
    right.add_child(other)
    page.add_child(left)
    page.add_child(right)
    root.add_child(page)
    navigation.prepare_layout()
    return SimpleNamespace(page=page, left=left, right=right, first=first,
                           field=field, button=button, closed=closed, last=last,
                           last_button=last_button, other=other)


def test_down_walks_open_section_contents_before_the_next_header(navigation, menu, driver):
    expected = [menu.first, menu.field, menu.button, menu.closed, menu.last, menu.last_button]
    for target in expected:
        driver.press_key(pygame.K_DOWN)
        assert navigation.focused is target
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.last_button
    assert not menu.field.editing


def test_up_reverses_section_order_and_does_not_jump_columns(navigation, menu, driver):
    navigation.set_focus(menu.last_button)
    for target in (menu.last, menu.closed, menu.button, menu.field, menu.first, menu.first):
        driver.press_key(pygame.K_UP)
        assert navigation.focused is target


def test_wrapping_stays_in_current_column(navigation, menu, driver):
    navigation.navigation_config.wrap = True
    navigation.set_focus(menu.last_button)
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.first
    driver.press_key(pygame.K_UP)
    assert navigation.focused is menu.last_button


@pytest.mark.parametrize("left_collapsed", [False, True])
@pytest.mark.parametrize("right_collapsed", [False, True])
def test_section_arrows_change_columns_in_one_press_without_toggling(
        navigation, menu, driver, left_collapsed, right_collapsed):
    if left_collapsed:
        menu.first.toggle(animated=False)
    if right_collapsed:
        menu.other.toggle(animated=False)
    navigation.set_focus(menu.first)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is menu.other
    # Extra presses at the edge must not open or enter the target section.
    driver.press_key(pygame.K_RIGHT)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is menu.other
    assert menu.first.collapsed is left_collapsed
    assert menu.other.collapsed is right_collapsed
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is menu.first
    assert menu.first.collapsed is left_collapsed
    assert menu.other.collapsed is right_collapsed


def test_down_can_enter_a_section_immediately_after_accept_opens_it(navigation, menu, driver):
    navigation.set_focus(menu.closed)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.closed.children[0]


def test_left_returns_to_header_and_accept_toggles_section(navigation, menu, driver):
    navigation.set_focus(menu.button)
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is menu.first and not menu.first.collapsed
    driver.press_key(pygame.K_LEFT)
    assert not menu.first.collapsed and navigation.focused is menu.first
    driver.press_key(pygame.K_RETURN)
    assert menu.first.collapsed
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.closed


def test_nested_sections_enter_and_leave_one_level_at_a_time(navigation, menu, driver):
    inner = section("Inner")
    control = Button("Deep control", size=(120, 32))
    inner.add_child(control)
    menu.first.add_child(inner)
    navigation.set_focus(menu.button)
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is inner
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is control
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is inner
    driver.press_key(pygame.K_RETURN)
    assert inner.collapsed
    driver.press_key(pygame.K_ESCAPE)
    assert navigation.focused is menu.first


def test_cancel_finishes_editing_before_returning_to_enclosing_header(navigation, menu, driver):
    navigation.set_focus(menu.field)
    driver.press_key(pygame.K_RETURN)
    driver.type_text("temporary")
    driver.press_key(pygame.K_ESCAPE)
    assert navigation.focused is menu.field and menu.field.get_text() == ""
    driver.press_key(pygame.K_ESCAPE)
    assert navigation.focused is menu.first


def test_modal_cancel_precedes_return_to_section_header(navigation, menu, driver):
    select = Select((0, 0, 180, 30), ["A", "B"])
    menu.first.add_child(select)
    navigation.set_focus(select)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_ESCAPE)
    assert navigation.focused is select and navigation.modal is None
    driver.press_key(pygame.K_ESCAPE)
    assert navigation.focused is menu.first


def test_horizontal_rows_keep_local_left_right_and_vertical_alignment(navigation, menu, driver):
    row = HBoxLayout((0, 0, 240, 32), spacing=10)
    controls = [Button(str(i), size=(60, 32)) for i in range(3)]
    for control in controls:
        row.add_child(control)
    after = Button("After row", size=(220, 32))
    menu.first.add_child(row)
    menu.first.add_child(after)
    navigation.set_focus(controls[0])
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is controls[1]
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is controls[2]
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is controls[1]
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is after
    driver.press_key(pygame.K_UP)
    assert navigation.focused is controls[1]
    navigation.set_focus(controls[0])
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is menu.first


def test_horizontal_column_transition_selects_a_header_not_random_content(navigation, menu, driver):
    navigation.set_focus(menu.button)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is menu.other
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is menu.first
    assert not menu.first.collapsed and not menu.other.collapsed


def test_plain_widget_wrappers_do_not_skip_their_remaining_children(navigation, menu, driver):
    wrapper = Widget((0, 0, 250, 90))
    one = Button("Wrapped one", size=(120, 30))
    two = Button("Wrapped two", pos=(0, 45), size=(120, 30))
    wrapper.add_child(one)
    wrapper.add_child(two)
    menu.first.add_child(wrapper)
    navigation.set_focus(menu.button)
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is one
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is two
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.closed


def test_offscreen_sections_inside_page_clip_are_reachable_by_scrolling(navigation, menu, driver):
    extra = [section("Extra {}".format(i)) for i in range(8)]
    for item in extra:
        item.add_child(Button("Extra control", size=(120, 32)))
        menu.left.add_child(item)
    navigation.set_focus(menu.last_button)
    for item in extra:
        driver.press_key(pygame.K_DOWN)
        assert navigation.focused is item
        driver.press_key(pygame.K_DOWN)
        assert navigation.focused is item.children[0]
        assert menu.left.get_children_clip_rect().contains(navigation.focused.get_navigation_rect())
    assert menu.left._scroll_y > 0
    assert menu.page.get_children_clip_rect().contains(navigation.focused.get_navigation_rect())


def test_disabled_nested_controls_and_empty_groups_are_skipped(navigation, menu, driver):
    menu.field.enabled = False
    menu.button.visible = False
    menu.first.add_child(Widget((0, 0, 100, 30)))
    navigation.set_focus(menu.first)
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.closed
    driver.press_key(pygame.K_UP)
    assert navigation.focused is menu.first


def test_explicit_directional_neighbor_still_overrides_tree_order(navigation, menu, driver):
    menu.first.navigation_neighbors[UIAction.DOWN] = menu.last
    navigation.set_focus(menu.first)
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.last


def test_slider_keeps_its_value_arrows_and_down_leaves_the_section(navigation, menu, driver):
    slider = Slider(size=(220, 24), value=50, step=5)
    menu.first.add_child(slider)
    navigation.set_focus(slider)
    driver.press_key(pygame.K_LEFT)
    assert slider.value == 45 and navigation.focused is slider
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.closed


def test_dpad_uses_the_same_nested_traversal(navigation, menu, driver):
    navigation.navigation_config.gamepad = True
    navigation.set_focus(menu.first)
    for target in (menu.field, menu.button, menu.closed):
        driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN)
        driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN, False)
        assert navigation.focused is target


def test_unmapped_horizontal_direction_stays_in_a_vertical_section(navigation, root, driver):
    container = section("Single column")
    narrow = Button("Narrow", size=(50, 32))
    wide = Button("Wide", size=(230, 32))
    container.add_child(narrow)
    container.add_child(wide)
    root.add_child(container)
    navigation.set_focus(narrow)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is narrow


def test_radio_is_one_navigation_stop_until_accept_starts_editing(navigation, menu, driver):
    radio = Radio((0, 0, 220, 90), ["A", "B", "C"])
    after = Button("After radio", size=(120, 32))
    menu.first.add_child(radio)
    menu.first.add_child(after)
    navigation.set_focus(menu.button)
    for expected_focus in (radio, after):
        driver.press_key(pygame.K_DOWN)
        assert navigation.focused is expected_focus
        assert radio.selected_index == 0 and not radio.editing
    for expected_focus in (radio, menu.button):
        driver.press_key(pygame.K_UP)
        assert navigation.focused is expected_focus
        assert radio.selected_index == 0 and not radio.editing


def test_radio_skips_unavailable_options_and_calls_only_changed_option(navigation, menu, driver):
    radio = Radio((0, 0, 220, 120), ["A", "B", "C", "D"])
    radio.options[1].enabled = False
    radio.options[2].visible = False
    callbacks = [Mock() for _ in radio.options]
    for option, callback in zip(radio.options, callbacks):
        option.click_bind(callback)
    menu.first.add_child(radio)
    navigation.set_focus(radio)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    assert radio.highlighted_index == 3 and radio.get_value() == "A"
    for callback in callbacks:
        callback.assert_not_called()
    driver.press_key(pygame.K_RETURN)
    assert radio.get_value() == "D" and not radio.editing
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is menu.closed and radio.get_value() == "D"
    navigation.set_focus(radio)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_UP)
    assert radio.highlighted_index == 0 and radio.get_value() == "D"
    driver.press_key(pygame.K_RETURN)
    assert radio.get_value() == "A"
    callbacks[0].assert_called_once()
    callbacks[3].assert_called_once()
    callbacks[1].assert_not_called()
    callbacks[2].assert_not_called()


def test_radio_horizontal_arrows_navigate_without_changing_selection(navigation, menu, driver):
    radio = Radio((0, 0, 220, 90), ["A", "B", "C"], default_index=1)
    menu.first.add_child(radio)
    navigation.set_focus(radio)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is menu.other and radio.selected_index == 1
    navigation.set_focus(radio)
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is menu.first and radio.selected_index == 1


def test_radio_in_horizontal_row_can_move_to_the_next_control(navigation, root, driver):
    row = HBoxLayout((20, 20, 500, 150), spacing=20)
    radio = Radio((0, 0, 220, 90), ["A", "B", "C"])
    button = Button("Right neighbor", size=(160, 32))
    row.add_child(radio)
    row.add_child(button)
    root.add_child(row)
    navigation.set_focus(radio)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is button and radio.get_value() == "A"
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is radio and radio.get_value() == "A"


def test_dpad_changes_radio_vertically_and_section_horizontally(navigation, menu, driver):
    navigation.navigation_config.gamepad = True
    radio = Radio((0, 0, 220, 90), ["A", "B", "C"])
    menu.first.add_child(radio)
    navigation.set_focus(radio)
    driver.controller_button(pygame.CONTROLLER_BUTTON_A)
    driver.controller_button(pygame.CONTROLLER_BUTTON_A, False)
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN)
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN, False)
    assert radio.get_value() == "A" and radio.highlighted_index == 1
    driver.controller_button(pygame.CONTROLLER_BUTTON_A)
    driver.controller_button(pygame.CONTROLLER_BUTTON_A, False)
    assert radio.get_value() == "B" and navigation.focused is radio
    navigation.set_focus(menu.first)
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_RIGHT)
    driver.controller_button(pygame.CONTROLLER_BUTTON_DPAD_RIGHT, False)
    assert navigation.focused is menu.other
    assert not menu.first.collapsed and not menu.other.collapsed


@pytest.mark.parametrize("wrap", [False, True])
def test_freely_positioned_section_arrows_never_enter_own_children(navigation, root, driver, wrap):
    navigation.navigation_config.wrap = wrap
    left = CollapsibleContainer((20, 20, 240, 160), title="Left")
    right = CollapsibleContainer((400, 20, 240, 160), title="Right")
    left.add_child(Button("Wide child", size=(230, 32)))
    right.add_child(Button("Right child", size=(230, 32)))
    root.add_child(left)
    root.add_child(right)
    navigation.set_focus(left)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is right
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is (left if wrap else right)
    assert not left.collapsed and not right.collapsed


def test_header_with_no_horizontal_neighbor_only_toggles_on_accept(navigation, root, driver):
    container = section("Only section", collapsed=True)
    container.add_child(Button("Child", size=(120, 32)))
    root.add_child(container)
    navigation.set_focus(container)
    driver.press_key(pygame.K_RIGHT)
    driver.press_key(pygame.K_LEFT)
    assert navigation.focused is container and container.collapsed
    driver.press_key(pygame.K_RETURN)
    assert not container.collapsed
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is container.children[0]
