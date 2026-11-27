import pygame
import pytest

from pygame_widget_kit import CodeEditor, Radio, Select, TextArea


@pytest.mark.parametrize("widget_type", [TextArea, CodeEditor])
def test_multiline_rendering_preserves_external_clip_and_document(root, driver, widget_type):
    text = "alpha\nbeta\ngamma"
    if widget_type is TextArea:
        widget = widget_type((20, 20, 160, 40), text_str=text, font_type=None,
                              text_color=(255, 0, 0))
    else:
        widget = widget_type((20, 20, 160, 40), initial_text=text, font_type=None,
                              text_color=(255, 0, 0))
    root.add_child(widget)
    driver.surface.set_clip((25, 25, 70, 20))
    before = driver.surface.get_clip()

    driver.frame(0)

    assert driver.surface.get_clip() == before
    assert widget.text_str == text if widget_type is TextArea else widget.get_text() == text
    # No text or background may escape the outer clip; no screenshot baselines.
    assert driver.surface.get_at((100, 30))[:3] == (0, 0, 0)
    assert driver.surface.get_at((30, 50))[:3] == (0, 0, 0)


@pytest.mark.parametrize("enabled", [True, False])
def test_text_area_content_is_clipped_to_its_own_padded_bounds(root, driver, enabled):
    area = TextArea((20, 20, 100, 35), text_str="long " * 30 + "\nmore text",
                     text_color=(255, 0, 0), font_type=None)
    area.enabled = enabled
    root.add_child(area)

    driver.frame(0)

    assert driver.surface.get_at((125, 30))[:3] == (250, 250, 250)
    assert driver.surface.get_at((30, 60))[:3] == (250, 250, 250)
    content = driver.surface.subsurface((26, 26, 88, 23))
    background = pygame.mask.from_threshold(content, (250, 250, 250), (1, 1, 1, 255))
    assert background.count() < content.get_width() * content.get_height()


def test_invisible_text_area_does_not_draw(root, driver):
    area = TextArea((20, 20, 200, 50), text_str="hidden", text_color=(255, 0, 0))
    area.visible = False
    root.add_child(area)

    driver.frame(0)

    background = pygame.mask.from_threshold(driver.surface, (250, 250, 250), (1, 1, 1, 255))
    assert background.count() == 800 * 600


def test_select_open_and_closed_frames_preserve_selection_and_restore_clip(root, driver):
    select = Select((20, 20, 180, 30), ["one", "two"])
    root.add_child(select)
    clip = driver.surface.get_clip()
    driver.frame(0)

    driver.click_widget(select)
    driver.frame(0)
    assert select.is_open and driver.manager.modal is select
    driver.click_widget(select.option_components[1])
    driver.frame(0)

    assert select.selected_value == "two" and not select.is_open
    assert driver.surface.get_clip() == clip


def test_radio_frames_keep_one_selection_after_switching_options(root, driver):
    radio = Radio((20, 20, 180, 100), ["one", "two"])
    root.add_child(radio)
    driver.frame(0)

    driver.click_widget(radio.options[1])
    driver.frame(0)

    assert radio.get_value() == "two"
    assert sum(option.index == radio.selected_index for option in radio.options) == 1


def test_editor_style_changes_after_a_frame_preserve_document_and_caret(root, driver):
    editor = CodeEditor((20, 20, 300, 80), font_type=None)
    root.add_child(editor)
    driver.click_widget(editor)
    driver.type_text("for x in xs")
    driver.frame(0)

    editor.set_keyword_style("for", {"color": (255, 0, 0), "bold": True})
    editor.set_token_styles({"x": {"color": (0, 0, 255), "italic": True}})
    driver.frame(0)

    assert editor.get_text() == "for x in xs"
    assert (editor.cursor_line, editor.cursor_col) == (0, 11)
