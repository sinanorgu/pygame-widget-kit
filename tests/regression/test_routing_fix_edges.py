"""Protect neighboring behaviors when fixing focus, clipping and modal routing."""

from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import Button, CollapsibleContainer, Select, Text, TextInput, VBoxLayout, Widget


def test_collapsed_content_cannot_intercept_a_visible_background_button(root, driver):
    behind = Button("Visible", pos=(30, 65), size=(150, 30))
    section = CollapsibleContainer((20, 20, 200, 200), collapsed=True,
                                    show_body_when_collapsed=False, header_height=30)
    hidden = Button("Hidden", size=(150, 40))
    hidden_callback, behind_callback = Mock(), Mock()
    hidden.click_bind(hidden_callback)
    behind.click_bind(behind_callback)
    section.add_child(hidden)
    root.add_child(behind)
    root.add_child(section)
    driver.frame(0)

    driver.click((100, 80))

    hidden_callback.assert_not_called()
    behind_callback.assert_called_once_with()


def test_expanded_section_children_beyond_nominal_height_are_clickable(root, driver):
    section = CollapsibleContainer((20, 20, 200, 60), header_height=30)
    for i in range(3):
        section.add_child(Button(str(i), size=(150, 40)))
    callback = Mock()
    section.children[-1].click_bind(callback)
    root.add_child(section)
    driver.frame(0)

    driver.click_widget(section.children[-1])

    callback.assert_called_once_with()


def test_dropdown_option_outside_section_body_remains_clickable(root, driver):
    section = CollapsibleContainer((20, 20, 200, 60), header_height=30)
    select = Select((0, 0, 150, 30), ["one", "two", "three"])
    section.add_child(select)
    root.add_child(section)
    driver.frame(0)
    driver.click_widget(select)
    driver.frame(0)

    driver.click_widget(select.option_components[-1])

    assert select.selected_value == "three" and not select.is_open
    assert driver.manager.modal is None


def test_dropdown_option_still_respects_outer_viewport_clip(root, driver):
    outer = VBoxLayout((20, 20, 200, 100))
    section = CollapsibleContainer((0, 0, 180, 60), header_height=30)
    select = Select((0, 0, 150, 30), ["one", "two", "three"])
    section.add_child(select)
    outer.add_child(section)
    root.add_child(outer)
    driver.frame(0)
    driver.click_widget(select)
    driver.frame(0)

    driver.click_widget(select.option_components[-1])

    assert select.selected_value == "one"
    assert not select.is_open and driver.manager.modal is None


def test_release_in_clipped_part_of_pressed_button_does_not_click(root, driver):
    parent = Widget((20, 20, 100, 60))
    parent.clip_children = True
    button = Button("Clipped", pos=(60, 10), size=(100, 30))
    callback = Mock()
    button.click_bind(callback)
    parent.add_child(button)
    root.add_child(parent)

    driver.mouse_down((100, 45))
    driver.mouse_up((160, 45))

    callback.assert_not_called()
    assert driver.manager.active is None and not button.active


@pytest.mark.parametrize("attribute", ["enabled", "visible"])
def test_unavailable_focused_input_loses_capture_selection_drag_and_hover(root, driver, attribute):
    field = TextInput((20, 20, 200, 60), initial_text="text")
    root.add_child(field)
    driver.mouse_down((30, 35))
    assert field.dragging and field.hovered and field.focused
    setattr(field, attribute, False)

    driver.frame(0)

    assert not field.dragging and not field.active and not field.focused and not field.hovered
    assert driver.manager.active is None and driver.manager.focused is None


def test_callback_can_open_another_modal_without_leaving_stale_capture(root, driver):
    button = Button("Open", pos=(20, 20))
    select = Select((300, 20, 150, 30), ["one", "two"])
    button.click_bind(select.open)
    root.add_child(button)
    root.add_child(select)

    driver.click_widget(button)
    driver.click_widget(select.option_components[1])

    assert select.selected_value == "two" and driver.manager.active is None
    assert not button.active and driver.manager.modal is None


def test_switching_between_populated_inputs_places_caret_on_the_first_click(root, driver):
    first = TextInput((20, 20, 200, 60), initial_text="first", font_type=None)
    second = TextInput((250, 20, 200, 60), initial_text="second", font_type=None)
    root.add_child(first)
    root.add_child(second)

    driver.click((26, 35))
    driver.type_text("A")
    driver.click((256, 35))
    driver.type_text("B")
    driver.click((26, 35))
    driver.type_text("C")

    assert first.get_text() == "CAfirst" and second.get_text() == "Bsecond"


@pytest.mark.parametrize("key,mods,selected", [
    (pygame.K_HOME, pygame.KMOD_SHIFT, "cd"),
    (pygame.K_END, pygame.KMOD_SHIFT, "ef"),
    (pygame.K_HOME, pygame.KMOD_CTRL | pygame.KMOD_SHIFT, "ab\ncd"),
    (pygame.K_END, pygame.KMOD_CTRL | pygame.KMOD_SHIFT, "ef\ngh"),
])
def test_home_end_selection_respects_line_and_document_boundaries(root, driver, key, mods, selected):
    field = TextInput((20, 20, 300, 120), initial_text="ab\ncdef\ngh", font_type=None)
    root.add_child(field)
    # Place the caret at column 2 of the second line on the first focus click.
    point = (26 + field.font.size("cd")[0], 26 + field.font.get_height() * 3 // 2)
    driver.click(point)

    driver.press_key(key, mods=mods)

    assert field.get_selected_text() == selected


@pytest.mark.parametrize("change_font", [False, True])
def test_text_resize_reflows_layout_without_requiring_manual_invalidation(root, driver, change_font):
    layout = VBoxLayout((20, 20, 300, 200), spacing=5)
    label = Text("small", font_size=15, font_type=None)
    button = Button("Next", size=(150, 30))
    layout.add_child(label)
    layout.add_child(button)
    root.add_child(layout)
    driver.frame(0)

    if change_font:
        label.update_font_size(45)
    else:
        label.set_text("A much longer label")
    driver.frame(0)

    assert label.rect[2:] == label.size
    assert button.absolute_rect[1] == label.absolute_rect[1] + label.size[1] + 5
