import pygame
import pytest

from pygame_widget_kit import CodeEditor, LoadingSpinner, Text, TextInput, Widget


@pytest.mark.parametrize("widget_type", [TextInput, CodeEditor])
def test_invisible_text_widget_does_not_draw(root, driver, widget_type):
    """BUG-10: subclass draw continues after the base visibility return."""
    field = widget_type((20, 20, 300, 80), initial_text="must stay hidden", text_color=(255, 0, 0))
    root.add_child(field)
    field.visible = False

    driver.frame(0)

    # A solid-color invariant checks visibility, not screenshot similarity.
    background = pygame.mask.from_threshold(driver.surface, (250, 250, 250), (1, 1, 1, 255))
    assert background.count() == driver.surface.get_width() * driver.surface.get_height()


def test_loading_spinner_attached_before_manager_creation_starts_automatically(root, surface, input_state, clock):
    """BUG-11: initial manager binding bypasses widget attachment hooks."""
    from pygame_widget_kit import UIManager
    from tests.helpers.driver import UIDriver

    spinner = LoadingSpinner((20, 20, 300, 60), speed_deg_per_sec=180, auto_start=True)
    root.add_child(spinner)
    manager = UIManager(root)
    driver = UIDriver(manager, surface, input_state, clock)

    driver.frame(0.5)

    assert spinner.angle == pytest.approx(90)


def test_changed_text_size_updates_component_geometry_and_nested_absolute_rects(root):
    """BUG-12: Text.size changes but rect/absolute_rect keep the old dimensions."""
    parent = Widget((20, 30, 400, 100))
    label = Text("a", pos=(10, 10), font_type=None)
    parent.add_child(label)
    root.add_child(parent)

    label.set_text("a considerably longer label")

    assert label.rect[2:] == label.size
    assert label.absolute_rect == (30, 40, *label.size)


def test_repeated_mouse_press_clears_the_previous_active_flag(root, driver):
    """BUG-13: a new press replaces the capture pointer but leaves the old flag set."""
    from pygame_widget_kit import Button

    first, second = Button(pos=(20, 20)), Button(pos=(300, 20))
    root.add_child(first)
    root.add_child(second)
    driver.mouse_down((100, 40))
    driver.mouse_down((380, 40))

    driver.mouse_up((380, 40))

    assert not first.active and not second.active and driver.manager.active is None
