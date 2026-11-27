from unittest.mock import Mock

import pytest

from pygame_widget_kit import (
    CodeEditor, ProgressBar, Radio, Select, Slider, Text, TextArea, TextInput, ToggleButton,
)
from pygame_widget_kit.CodeEditor import HighlightStyle
from tests.helpers.cases import FILTER_CASES


@pytest.mark.parametrize("value,expected", [(-100, 10), (10, 10), (55, 55), (90, 90), (500, 90)])
def test_slider_value_is_clamped_to_range(value, expected):
    slider = Slider(min_value=10, max_value=90)

    slider.set_value(value)

    assert slider.get_value() == expected


def test_slider_change_callback_only_runs_on_actual_changes():
    slider = Slider(value=25)
    callback = Mock()
    slider.change_bind(callback, "token", slider)

    slider.set_value(50)
    slider.set_value(50)

    callback.assert_called_once_with("token", slider)


def test_slider_equal_limits_are_stable():
    slider = Slider(min_value=4, max_value=4, value=100)

    slider.set_value(-200)

    assert slider.get_value() == 4


@pytest.mark.parametrize("index,expected", [(-1, 0), (0, 0), (1, 1), (2, 2), (3, 0)])
def test_radio_set_index_accepts_only_available_options(index, expected):
    radio = Radio((20, 20, 120, 100), ["a", "b", "c"])

    radio.set_index(index)

    assert radio.selected_index == expected
    assert radio.get_value() == ["a", "b", "c"][expected]


def test_empty_radio_has_no_value():
    assert Radio((0, 0, 100, 100), []).get_value() is None


@pytest.mark.parametrize("mode,incoming,expected", FILTER_CASES)
def test_text_input_public_insert_text_applies_character_filter(mode, incoming, expected):
    field = TextInput((20, 20, 300, 100), allowed_char_mode=mode)

    field.insert_text(incoming)

    assert field.get_text() == expected


@pytest.mark.parametrize("multiline,expected", [(True, "a\nb\nc"), (False, "abc")])
def test_text_input_insert_normalizes_newlines_and_discards_control_characters(multiline, expected):
    field = TextInput((20, 20, 300, 100), allow_multiline=multiline)

    field.insert_text("a\r\nb\rc\x00")

    assert field.get_value() == expected


def test_text_input_set_value_and_clear_reset_selection_and_cursor():
    field = TextInput((20, 20, 300, 100), initial_text="old")

    field.set_value("new\ntext")
    assert field.get_text() == "new\ntext"
    assert (field.cursor_line, field.cursor_col) == (0, 0)
    field.clear()

    assert field.get_text() == ""
    assert not field.has_selection()
    assert field.get_selection_range() is None
    assert field.get_selected_text() == ""


def test_text_input_public_insert_undo_and_redo():
    field = TextInput((20, 20, 300, 100))
    field.insert_text("first")
    field.insert_text(" second")

    field.undo()
    assert field.get_text() == "first"
    field.redo()

    assert field.get_text() == "first second"


def test_toggle_state_setter_is_idempotent_and_passes_bound_arguments():
    toggle = ToggleButton()
    callback = Mock()
    toggle.bind_on_toggle(callback, toggle)

    toggle.set_state(True, animated=False)
    toggle.set_state(True, animated=False)

    assert toggle.get_state() is True and toggle.knob_progress == 1
    callback.assert_called_once_with(toggle)


def test_select_set_value_updates_label_and_emits_callback(root, manager):
    select = Select((20, 20, 120, 30), ["a", "b"])
    root.add_child(select)
    callback = Mock()
    select.bind_on_option_chance(callback, select, "value")

    select.set_value("b")

    assert select.selected_value == "b" and select.text.text_str == "b"
    callback.assert_called_once_with(select, "value")


def test_text_set_text_and_font_updates_rebuild_public_size():
    label = Text("a", font_type=None)
    before = label.size

    label.set_text("longer text")
    assert label.size[0] > before[0]
    label.update_font_size(40)
    label.update_font_type(None)

    assert label.size == label.render.get_size()
    assert label.font_size == 40


def test_text_area_preserves_multiline_and_blank_lines():
    area = TextArea((20, 20, 300, 100), "one\n\nthree", font_type=None)

    assert area.lines == ["one", "", "three"]
    area.set_text("replacement")

    assert area.lines == ["replacement"]


@pytest.mark.parametrize("text,expected", [
    ("one two three", ["one two", "three"]), ("longword", ["longword"]),
    ("", [""]), ("one\ntwo", ["one", "two"]),
])
def test_text_area_wraps_at_word_boundaries(text, expected):
    area = TextArea((20, 20, 300, 100), text, max_chars_per_line=7)

    assert area.lines == expected


def test_text_area_font_updates_preserve_text_and_rebuild_lines():
    area = TextArea((20, 20, 300, 100), "hello\nworld", font_type=None)
    old_height = area.line_height

    area.update_font_size(40)
    area.update_font_type(None)

    assert area.lines == ["hello", "world"]
    assert area.line_height > old_height
    assert len(area.line_renders) == 2


@pytest.mark.parametrize("value,expected", [(-10, 0), (25, 25), (100, 100), (200, 100)])
def test_progress_value_clamps_without_animation(value, expected):
    progress = ProgressBar((20, 20, 300, 40), animate_value_change=False)

    progress.set_value(value)

    assert progress.get_value() == expected
    assert progress.get_progress_ratio() == expected / 100


def test_progress_range_normalization_increment_and_callback():
    progress = ProgressBar((20, 20, 300, 40), min_value=100, max_value=0, value=40)
    callback = Mock()
    progress.bind_on_value_change(callback, progress)

    progress.increment(20)
    callback.assert_called_once_with(progress)
    progress.set_range(20, 50)

    assert progress.get_value() == 50
    assert progress.get_progress_ratio() == 1


def test_progress_equal_range_has_zero_ratio():
    progress = ProgressBar((20, 20, 300, 40), min_value=5, max_value=5)
    assert progress.get_value() == 5 and progress.get_progress_ratio() == 0


def test_progress_public_display_options_use_documented_fallbacks():
    progress = ProgressBar((20, 20, 300, 40))

    progress.set_show_text(False)
    progress.set_text_display_mode("invalid")
    progress.set_text_position("invalid")

    assert progress.show_text is False
    assert progress.text_display_mode == progress.TEXT_MODE_VALUE_MAX
    assert progress.text_position == progress.TEXT_POSITION_RIGHT


def test_editor_styles_accept_dict_rgb_and_highlightstyle():
    editor = CodeEditor((20, 20, 300, 100))

    editor.set_keyword_styles({"for": {"color": (1, 2, 3), "bold": True}})
    editor.set_token_styles({"=": (4, 5, 6)})
    editor.set_keyword_style("while", HighlightStyle((7, 8, 9), italic=True))

    assert editor.keyword_styles["for"] == HighlightStyle((1, 2, 3), bold=True)
    assert editor.token_styles["="] == HighlightStyle((4, 5, 6))
    assert editor.keyword_styles["while"].italic
    editor.remove_keyword_style("while")
    assert "while" not in editor.keyword_styles


def test_editor_completion_provider_receives_public_document_cursor_and_prefix():
    editor = CodeEditor((20, 20, 300, 100), initial_text="x = fo")
    provider = Mock(return_value=iter(["for", "format"]))
    editor.set_autocomplete_provider(provider)

    completions = editor.request_completions()

    provider.assert_called_once_with("x = fo", (0, 6), "fo")
    assert completions == ["for", "format"]


def test_editor_without_provider_returns_no_completions():
    editor = CodeEditor((20, 20, 300, 100))
    assert editor.request_completions() == []
