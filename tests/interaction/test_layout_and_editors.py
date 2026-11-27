from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import CodeEditor, CollapsibleContainer, TextInput, UIComponent, VBoxLayout


def test_editor_typing_and_cursor_motion_refresh_autocomplete(root, driver):
    editor = CodeEditor((20, 20, 360, 120))
    root.add_child(editor)
    provider = Mock(return_value=["for", "format"])
    editor.set_autocomplete_provider(provider)
    driver.click_widget(editor)

    driver.type_text("fo")

    assert editor.get_current_prefix() == "fo"
    assert editor.autocomplete_items == ["for", "format"]
    provider.assert_called_with("fo", (0, 2), "fo")
    driver.press_key(pygame.K_LEFT)
    provider.assert_called_with("fo", (0, 1), "f")


@pytest.mark.parametrize("modifier", [pygame.KMOD_CTRL, pygame.KMOD_META])
def test_editor_explicit_completion_shortcut_does_not_insert_space(root, driver, modifier):
    editor = CodeEditor((20, 20, 360, 120))
    root.add_child(editor)
    driver.click_widget(editor)
    driver.type_text("fo")
    provider = Mock(return_value=["for"])
    editor.set_autocomplete_provider(provider)

    driver.press_key(pygame.K_SPACE, mods=modifier)

    provider.assert_called_once_with("fo", (0, 2), "fo")
    assert editor.get_text() == "fo" and editor.autocomplete_items == ["for"]


def test_editor_multiline_selection_replacement_and_redo(root, driver):
    editor = CodeEditor((20, 20, 360, 120), font_type=None)
    root.add_child(editor)
    driver.click_widget(editor)
    driver.type_text("for x:\npass")
    driver.press_key(pygame.K_a, mods=pygame.KMOD_CTRL)
    assert editor.get_selected_text() == "for x:\npass"

    driver.type_text("done")
    assert editor.get_text() == "done"
    driver.press_key(pygame.K_z, mods=pygame.KMOD_CTRL)
    assert editor.get_text() == "for x:\npass"
    driver.press_key(pygame.K_y, mods=pygame.KMOD_CTRL)

    assert editor.get_text() == "done"


@pytest.mark.parametrize("legacy", [False, True])
def test_scroll_wheel_repositions_layout_children_and_clamps_at_both_ends(root, driver, legacy):
    layout = VBoxLayout((20, 20, 200, 100), scrollable=True, show_scrollbar=False)
    children = [UIComponent((0, 0, 150, 40)) for _ in range(5)]
    for child in children:
        layout.add_child(child)
    root.add_child(layout)
    driver.frame(0)

    driver.scroll(-1, pos=(100, 50), legacy=legacy)
    driver.frame(0)
    assert children[0].absolute_rect[1] == -12
    driver.scroll(-100, pos=(100, 50), legacy=legacy)
    driver.frame(0)
    assert children[-1].absolute_rect[1] + 40 == 120
    driver.scroll(100, pos=(100, 50), legacy=legacy)
    driver.frame(0)

    assert children[0].absolute_rect[1] == 20


def test_smooth_scroll_advances_only_with_controlled_clock(root, driver):
    layout = VBoxLayout((20, 20, 200, 100), scrollable=True, smooth_scroll=True,
                         show_scrollbar=False)
    first = UIComponent((0, 0, 150, 40))
    layout.add_child(first)
    for _ in range(4):
        layout.add_child(UIComponent((0, 0, 150, 40)))
    root.add_child(layout)
    driver.frame(0)

    driver.scroll(-2, pos=(100, 40))
    driver.frame(0)
    assert first.absolute_rect[1] == 20
    driver.frame(0.016)
    assert -44 < first.absolute_rect[1] < 20
    for _ in range(50):
        driver.frame(0.016)

    assert first.absolute_rect[1] == -44


def test_scrollbar_drag_scrolls_content_and_releases_capture_outside_container(root, driver):
    layout = VBoxLayout((20, 20, 200, 100), scrollable=True)
    children = [UIComponent((0, 0, 150, 40)) for _ in range(5)]
    for child in children:
        layout.add_child(child)
    root.add_child(layout)
    driver.frame(0)
    # Default 10px scrollbar, a 100px track and a 50px thumb.
    thumb_center = (215, 45)

    driver.drag(thumb_center, (215, 300))

    assert children[-1].absolute_rect[1] + 40 == 120
    assert driver.manager.active is None and not layout.active
    before = children[0].absolute_rect
    driver.move_mouse((215, 30))
    driver.frame(0)
    assert children[0].absolute_rect == before


def test_disable_scrolling_restores_original_child_positions(root, driver):
    layout = VBoxLayout((20, 20, 200, 100), scrollable=True)
    first = UIComponent((0, 0, 150, 70))
    layout.add_child(first)
    layout.add_child(UIComponent((0, 0, 150, 70)))
    root.add_child(layout)
    driver.frame(0)
    driver.scroll(-1, pos=(80, 50))
    driver.frame(0)
    assert first.absolute_rect[1] < 20

    layout.set_scrollable(False)
    driver.frame(0)

    assert first.absolute_rect[1] == 20


def test_collapsible_header_click_animates_and_reflows_siblings(root, driver):
    outer = VBoxLayout((20, 20, 300, 400), spacing=5)
    collapsible = CollapsibleContainer((0, 0, 200, 180), padding=10, header_height=30)
    collapsible.add_child(UIComponent((0, 0, 100, 50)))
    sibling = UIComponent((0, 0, 100, 30))
    outer.add_child(collapsible)
    outer.add_child(sibling)
    root.add_child(outer)
    driver.frame(0)
    assert sibling.absolute_rect[1] == 125

    driver.click((170, 35))
    driver.frame(0.08)
    assert collapsible.collapsed and collapsible.animated_height_ratio == pytest.approx(0.5)
    driver.frame(0.08)

    assert collapsible.animated_height_ratio == 0
    assert sibling.absolute_rect[1] == 75


@pytest.mark.parametrize("widget_type", [TextInput, CodeEditor])
def test_multiline_wheel_scroll_changes_mouse_to_text_mapping(root, driver, widget_type):
    editor = widget_type((20, 20, 250, 80), initial_text="\n".join("abcdef" for _ in range(15)),
                          font_type=None, show_scrollbars=True)
    root.add_child(editor)
    driver.click_widget(editor)
    driver.press_key(pygame.K_UP, mods=pygame.KMOD_META)

    driver.scroll(-1, pos=(80, 50))
    # The same viewport coordinate now points at line 3 after a 3-line wheel step.
    driver.click((26, 26 + editor.font.get_height() // 2))

    assert (editor.cursor_line, editor.cursor_col) == (3, 0)
