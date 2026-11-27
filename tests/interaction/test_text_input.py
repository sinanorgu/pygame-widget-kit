import pygame
import pytest

from pygame_widget_kit import Button, TextInput
from tests.helpers.cases import FILTER_CASES


@pytest.fixture
def field(root):
    widget = TextInput((20, 20, 360, 140), font_type=None)
    root.add_child(widget)
    return widget


def focus_for_editing(field, driver):
    driver.click_widget(field)
    assert driver.manager.focused is field and field.focused


def test_click_focus_then_keyboard_typing(field, driver):
    focus_for_editing(field, driver)

    driver.type_text("Hello World")

    assert field.get_text() == "Hello World"
    assert (field.cursor_line, field.cursor_col) == (0, 11)


@pytest.mark.parametrize("key,expected,cursor", [
    (pygame.K_BACKSPACE, "ac", (0, 1)), (pygame.K_DELETE, "ab", (0, 2)),
])
def test_backspace_and_delete_remove_the_correct_character(field, driver, key, expected, cursor):
    focus_for_editing(field, driver)
    driver.type_text("abc")
    driver.press_key(pygame.K_LEFT)

    driver.press_key(key)

    assert field.get_text() == expected
    assert (field.cursor_line, field.cursor_col) == cursor


def test_left_and_right_move_caret_and_insert_at_new_location(field, driver):
    focus_for_editing(field, driver)
    driver.type_text("abc")

    driver.press_key(pygame.K_LEFT)
    driver.press_key(pygame.K_LEFT)
    driver.type_text("X")
    driver.press_key(pygame.K_RIGHT)

    assert field.get_text() == "aXbc"
    assert (field.cursor_line, field.cursor_col) == (0, 3)


@pytest.mark.parametrize("key,expected", [(pygame.K_HOME, 0), (pygame.K_END, 4)])
def test_home_and_end_move_to_line_boundaries(field, driver, key, expected):
    focus_for_editing(field, driver)
    driver.type_text("abcd")
    driver.press_key(pygame.K_LEFT)

    driver.press_key(key)

    assert (field.cursor_line, field.cursor_col) == (0, expected)


def test_shift_arrows_select_text_then_typing_replaces_selection(field, driver):
    focus_for_editing(field, driver)
    driver.type_text("abcd")
    with driver.modifiers(pygame.KMOD_SHIFT):
        driver.press_key(pygame.K_LEFT)
        driver.press_key(pygame.K_LEFT)
    assert field.get_selected_text() == "cd"
    assert field.get_selection_range() == ((0, 2), (0, 4))

    driver.type_text("Z")

    assert field.get_text() == "abZ" and not field.has_selection()


@pytest.mark.parametrize("key", [pygame.K_BACKSPACE, pygame.K_DELETE])
def test_deleting_selected_text_collapses_selection(field, driver, key):
    focus_for_editing(field, driver)
    driver.type_text("abcd")
    driver.press_key(pygame.K_a, mods=pygame.KMOD_CTRL)

    driver.press_key(key)

    assert field.get_text() == "" and not field.has_selection()
    assert (field.cursor_line, field.cursor_col) == (0, 0)


def test_mouse_drag_selects_text_and_release_ends_selection_drag(field, driver):
    focus_for_editing(field, driver)
    driver.type_text("abcd")
    x = field.absolute_rect[0] + field.padding
    y = field.absolute_rect[1] + field.padding + field.font.get_height() // 2
    end = x + field.font.size("ab")[0]

    driver.drag((x, y), (end, y))

    assert field.get_selected_text() == "ab"
    assert not field.dragging and driver.manager.active is None


@pytest.mark.parametrize("mode,incoming,expected", FILTER_CASES)
def test_keyboard_typing_respects_all_character_filter_modes(root, driver, mode, incoming, expected):
    field = TextInput((20, 20, 360, 100), allowed_char_mode=mode)
    root.add_child(field)
    focus_for_editing(field, driver)

    driver.type_text(incoming)

    assert field.get_text() == expected


@pytest.mark.parametrize("modifier", [pygame.KMOD_CTRL, pygame.KMOD_META])
def test_copy_cut_and_paste_use_memory_clipboard(field, driver, clipboard, modifier):
    focus_for_editing(field, driver)
    driver.type_text("copy me")
    driver.press_key(pygame.K_a, mods=modifier)

    driver.press_key(pygame.K_c, mods=modifier)
    clipboard.put.assert_called_once_with(pygame.SCRAP_TEXT, b"copy me")
    assert field.get_text() == "copy me"
    driver.press_key(pygame.K_x, mods=modifier)
    assert field.get_text() == ""
    driver.press_key(pygame.K_v, mods=modifier)

    assert field.get_text() == "copy me"
    assert clipboard.put.call_count == 2
    clipboard.get.assert_called_with(pygame.SCRAP_TEXT)


def test_paste_replaces_selected_text_and_can_be_undone(field, driver, clipboard):
    focus_for_editing(field, driver)
    driver.type_text("old")
    clipboard.put(pygame.SCRAP_TEXT, b"new\x00")
    driver.press_key(pygame.K_a, mods=pygame.KMOD_CTRL)

    driver.press_key(pygame.K_v, mods=pygame.KMOD_CTRL)
    assert field.get_text() == "new"
    driver.press_key(pygame.K_z, mods=pygame.KMOD_CTRL)

    assert field.get_text() == "old"


def test_undo_and_redo_restore_typed_word(field, driver):
    focus_for_editing(field, driver)
    driver.type_text("hello")

    driver.press_key(pygame.K_z, mods=pygame.KMOD_CTRL)
    assert field.get_text() == ""
    driver.press_key(pygame.K_z, mods=pygame.KMOD_CTRL | pygame.KMOD_SHIFT)

    assert field.get_text() == "hello"


def test_focus_loss_stops_keyboard_edits(field, root, driver):
    button = Button("Done", pos=(420, 20))
    root.add_child(button)
    focus_for_editing(field, driver)
    driver.type_text("before")

    driver.click_widget(button)
    driver.type_text("after")

    assert field.get_text() == "before" and not field.focused


@pytest.mark.parametrize("attribute", ["visible", "enabled"])
def test_unavailable_input_does_not_accept_typing(field, driver, attribute):
    setattr(field, attribute, False)

    driver.click_widget(field)
    driver.type_text("ignored")

    assert field.get_text() == ""
    assert driver.manager.focused is not field


def test_empty_input_deletion_and_arrow_boundaries_are_safe(field, driver):
    focus_for_editing(field, driver)

    for key in (pygame.K_BACKSPACE, pygame.K_DELETE, pygame.K_LEFT, pygame.K_RIGHT,
                pygame.K_UP, pygame.K_DOWN):
        driver.press_key(key)

    assert field.get_text() == "" and (field.cursor_line, field.cursor_col) == (0, 0)
    assert field.get_selected_text() == ""


def test_multiline_return_backspace_and_delete_join_lines(field, driver):
    focus_for_editing(field, driver)
    driver.type_text("ab\ncd")
    assert field.lines == ["ab", "cd"]
    driver.press_key(pygame.K_LEFT)
    driver.press_key(pygame.K_LEFT)

    driver.press_key(pygame.K_BACKSPACE)
    assert field.get_text() == "abcd"
    driver.press_key(pygame.K_RETURN)
    driver.press_key(pygame.K_LEFT)
    driver.press_key(pygame.K_DELETE)

    assert field.get_text() == "abcd"


def test_multiline_vertical_caret_movement_preserves_preferred_column(field, driver):
    focus_for_editing(field, driver)
    driver.type_text("longer\nx\nabcde")

    driver.press_key(pygame.K_UP)
    assert (field.cursor_line, field.cursor_col) == (1, 1)
    driver.press_key(pygame.K_UP)
    assert (field.cursor_line, field.cursor_col) == (0, 5)
    driver.press_key(pygame.K_DOWN)
    assert (field.cursor_line, field.cursor_col) == (1, 1)


def test_single_line_input_rejects_return(root, driver):
    field = TextInput((20, 20, 360, 40), allow_multiline=False)
    root.add_child(field)
    focus_for_editing(field, driver)

    driver.type_text("a\nb")

    assert field.get_text() == "ab"


def test_caret_blink_uses_controlled_time_and_stops_after_blur(field, driver):
    focus_for_editing(field, driver)
    driver.frame(0)
    initial = field.caret_visible

    driver.frame(0.499)
    assert field.caret_visible == initial
    driver.frame(0.001)
    assert field.caret_visible != initial
    driver.click((700, 500))
    driver.frame(0)

    assert not field.focused and not field.caret_visible


def test_right_click_context_menu_copy_closes_modal_and_restores_focus(field, driver, clipboard):
    focus_for_editing(field, driver)
    driver.type_text("hello")
    driver.press_key(pygame.K_a, mods=pygame.KMOD_CTRL)

    driver.right_click((50, 40))
    menu = field.context_menu
    assert menu is not None and driver.manager.modal is menu
    driver.click_widget(menu.children[0])

    clipboard.put.assert_called_once_with(pygame.SCRAP_TEXT, b"hello")
    assert field.context_menu is None and driver.manager.modal is None
    assert driver.manager.focused is field
