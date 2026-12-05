"""Radio navigation, preview and committed selection are separate states."""

from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import Button, NavigationConfig, Radio, Slider, TextInput, VBoxLayout


@pytest.fixture
def navigation(manager):
    manager.navigation_config = NavigationConfig(gamepad=False)
    manager.navigation_enabled = True
    yield manager
    manager.close()


@pytest.fixture
def menu(root, navigation):
    column = VBoxLayout((20, 20, 260, 220), spacing=10)
    before = Button("Before", size=(180, 32))
    radio = Radio((0, 0, 220, 90), ["A", "B", "C"])
    after = Button("After", size=(180, 32))
    for component in (before, radio, after):
        column.add_child(component)
    root.add_child(column)
    navigation.set_focus(radio)
    return before, radio, after


@pytest.mark.parametrize("exit_key", [pygame.K_UP, pygame.K_DOWN])
def test_committed_middle_option_survives_leaving_the_group(navigation, menu, driver, exit_key):
    before, radio, after = menu
    callback = Mock()
    radio.options[1].click_bind(callback)
    driver.press_key(pygame.K_RETURN)
    assert radio.editing and radio.get_value() == "A"
    driver.press_key(pygame.K_DOWN)
    assert radio.highlighted_index == 1 and radio.get_value() == "A"
    callback.assert_not_called()
    driver.press_key(pygame.K_RETURN)
    assert not radio.editing and radio.get_value() == "B"
    driver.press_key(exit_key)
    assert navigation.focused is (before if exit_key == pygame.K_UP else after)
    assert radio.get_value() == "B"
    callback.assert_called_once()


def test_one_held_accept_does_not_both_enter_and_commit(navigation, menu, driver):
    _, radio, _ = menu
    callback = Mock()
    radio.options[1].click_bind(callback)
    driver.key_down(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    driver.key_down(pygame.K_RETURN)
    driver.update(1)
    assert radio.editing and radio.get_value() == "A"
    callback.assert_not_called()
    driver.key_up(pygame.K_RETURN)
    driver.press_key(pygame.K_RETURN)
    assert not radio.editing and radio.get_value() == "B"
    callback.assert_called_once()


def test_escape_cancels_preview_then_normal_navigation_can_skip_the_group(navigation, menu, driver):
    _, radio, after = menu
    callback = Mock()
    radio.options[1].click_bind(callback)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    driver.press_key(pygame.K_ESCAPE)
    assert navigation.focused is radio and not radio.editing
    assert radio.get_value() == "A" and radio.highlighted_index == 0
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is after and radio.get_value() == "A"
    callback.assert_not_called()


def test_editing_keeps_directional_input_inside_the_group(navigation, menu, driver):
    _, radio, _ = menu
    navigation.navigation_config.wrap = True
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_UP)
    assert radio.highlighted_index == 0
    for _ in range(4):
        driver.press_key(pygame.K_DOWN)
    assert radio.highlighted_index == 2 and radio.get_value() == "A"
    driver.press_key(pygame.K_LEFT)
    driver.press_key(pygame.K_RIGHT)
    assert navigation.focused is radio and radio.editing
    assert radio.get_value() == "A"


def test_focus_outline_shows_preview_while_selection_dot_keeps_saved_value(navigation, menu, driver):
    _, radio, _ = menu
    assert radio.get_navigation_rect() == pygame.Rect(radio.absolute_rect)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    driver.frame(0)
    active_rect = pygame.Rect(radio.options[1].absolute_rect)
    assert radio.get_navigation_rect() == active_rect
    assert driver.surface.get_at((active_rect.right - 2, active_rect.top + 2))[:3] == navigation.navigation_config.focus_color
    for index, option in enumerate(radio.options[:2]):
        x, y = option.absolute_rect[:2]
        dx, dy = option.circle_center_offset
        color = driver.surface.get_at((x + dx, y + dy))[:3]
        assert color == (radio.check_color if index == 0 else radio.color)


def test_large_group_can_be_skipped_or_scrolled_while_previewing(navigation, root, driver):
    column = VBoxLayout((20, 20, 260, 100), scrollable=True)
    radio = Radio((0, 0, 220, 600), [str(i) for i in range(20)])
    after = Button("After", size=(180, 32))
    column.add_child(radio)
    column.add_child(after)
    root.add_child(column)
    navigation.set_focus(radio)
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is after and radio.get_value() == "0"
    navigation.set_focus(radio)
    driver.press_key(pygame.K_RETURN)
    for _ in range(8):
        driver.press_key(pygame.K_DOWN)
    assert radio.highlighted_index == 8 and radio.get_value() == "0"
    assert column.get_children_clip_rect().contains(radio.get_navigation_rect())
    driver.press_key(pygame.K_RETURN)
    assert radio.get_value() == "8" and not radio.editing
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is after and radio.get_value() == "8"


def test_focus_loss_discards_unconfirmed_preview(navigation, menu, driver):
    _, radio, after = menu
    callback = Mock()
    radio.options[1].click_bind(callback)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    driver.press_key(pygame.K_TAB)
    assert navigation.focused is after and not radio.editing
    assert radio.get_value() == "A"
    navigation.set_focus(radio)
    assert not radio.editing and radio.highlighted_index == 0
    callback.assert_not_called()


def test_mouse_selection_still_commits_directly(navigation, menu, driver):
    _, radio, _ = menu
    callback = Mock()
    radio.options[1].click_bind(callback)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    driver.press_key(pygame.K_DOWN)
    driver.click_widget(radio.options[1])
    assert radio.get_value() == "B" and not radio.editing
    assert radio.highlighted_index == 1 and navigation.focused is radio
    callback.assert_called_once()


def test_programmatic_selection_ends_an_outdated_preview(navigation, menu, driver):
    _, radio, after = menu
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    radio.set_index(2)
    assert radio.get_value() == "C" and not radio.editing
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is after and radio.get_value() == "C"


def test_disabling_navigation_discards_preview_and_reenable_keeps_group_idle(navigation, menu, driver):
    _, radio, after = menu
    callback = Mock()
    radio.options[1].click_bind(callback)
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_DOWN)
    assert radio.editing and radio.highlighted_index == 1
    navigation.navigation_enabled = False
    assert not radio.editing and radio.get_value() == "A"
    navigation.navigation_enabled = True
    driver.press_key(pygame.K_DOWN)
    assert navigation.focused is after and radio.get_value() == "A"
    callback.assert_not_called()


@pytest.mark.parametrize("factory", [
    lambda: Radio((20, 20, 220, 90), ["A", "B", "C"]),
    lambda: Slider(pos=(20, 20)),
    lambda: TextInput((20, 20, 220, 40)),
], ids=["radio", "slider", "text_input"])
def test_disabling_navigation_ends_editing_through_the_common_contract(navigation, root, driver, factory):
    widget = factory()
    root.add_child(widget)
    navigation.set_focus(widget)
    driver.press_key(pygame.K_RETURN)
    assert widget.editing
    navigation.navigation_enabled = False
    assert not widget.editing
