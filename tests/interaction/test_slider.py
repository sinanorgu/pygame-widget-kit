from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import Slider


@pytest.fixture
def slider(root):
    widget = Slider(pos=(20, 20), size=(200, 20), min_value=10, max_value=90, value=10)
    root.add_child(widget)
    return widget


@pytest.mark.parametrize("pos,expected", [((30, 30), 10), ((120, 30), 50), ((210, 30), 90)])
def test_slider_track_click_sets_value_and_releases_capture(slider, driver, pos, expected):
    driver.click(pos)
    driver.frame(0)

    assert slider.get_value() == pytest.approx(expected)
    assert not slider.dragging and not slider.active and driver.manager.active is None


def test_handle_drag_updates_value_while_pressed_and_emits_callback(slider, driver):
    callback = Mock()
    slider.change_bind(callback, slider, "changed")

    driver.mouse_down((30, 30))
    driver.frame(0)
    driver.move_mouse((120, 30))
    driver.frame(0.016)

    assert slider.dragging and slider.active
    assert slider.get_value() == pytest.approx(50)
    callback.assert_called_once_with(slider, "changed")
    driver.mouse_up((120, 30))
    driver.frame(0)
    assert not slider.dragging and not slider.active


@pytest.mark.parametrize("end,expected", [((-100, 200), 10), ((500, 200), 90)])
def test_drag_beyond_slider_bounds_clamps_and_cleans_up_after_release(slider, driver, end, expected):
    driver.drag((30, 30), end)

    assert slider.get_value() == expected
    assert driver.manager.active is None and not slider.active and not slider.dragging
    assert not pygame.mouse.get_pressed()[0]


def test_disabled_slider_does_not_change_or_capture_input(slider, driver):
    callback = Mock()
    slider.change_bind(callback)
    slider.enabled = False

    driver.drag((120, 30), (210, 30))

    assert slider.get_value() == 10
    assert driver.manager.focused is not slider
    callback.assert_not_called()


def test_track_press_updates_value_on_frame_before_release(slider, driver):
    driver.mouse_down((165, 30))
    driver.frame(0.016)

    assert slider.get_value() == pytest.approx(70)
    assert driver.manager.active is slider
