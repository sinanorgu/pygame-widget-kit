import pygame
import pytest

from pygame_widget_kit import CollapsibleContainer, HBoxLayout, UIComponent, VBoxLayout


@pytest.mark.parametrize("align,x", [("left", 10), ("center", 80), ("right", 150)])
def test_vbox_positions_children_with_padding_spacing_and_alignment(align, x):
    layout = VBoxLayout((30, 40, 200, 200), padding=10, spacing=7, align=align)
    first, second = UIComponent((90, 90, 40, 20)), UIComponent((0, 0, 40, 30))
    layout.add_child(first)
    layout.add_child(second)

    layout.layout_children()

    assert first.rect == (x, 10, 40, 20)
    assert second.rect == (x, 37, 40, 30)
    assert second.absolute_rect == (30 + x, 77, 40, 30)


@pytest.mark.parametrize("align,y", [("top", 10), ("center", 80), ("bottom", 150)])
def test_hbox_positions_children_with_padding_spacing_and_alignment(align, y):
    layout = HBoxLayout((30, 40, 200, 200), padding=10, spacing=7, align=align)
    first, second = UIComponent((0, 0, 20, 40)), UIComponent((0, 0, 30, 40))
    layout.add_child(first)
    layout.add_child(second)

    layout.layout_children()

    assert first.rect == (10, y, 20, 40)
    assert second.rect == (37, y, 30, 40)


def test_layout_excludes_invisible_children_and_reflows_after_public_invalidation():
    layout = VBoxLayout((20, 20, 200, 200), spacing=5)
    first, second = UIComponent((0, 0, 40, 20)), UIComponent((0, 0, 40, 20))
    layout.add_child(first)
    layout.add_child(second)
    layout.layout_children()
    first.visible = False

    layout.mark_layout_dirty()
    layout.layout_children()

    assert second.rect[1] == 0


def test_clean_nested_layout_tracks_parent_movement():
    outer = VBoxLayout((20, 30, 200, 200), padding=10)
    inner = HBoxLayout((0, 0, 100, 60), padding=5)
    child = UIComponent((0, 0, 40, 20))
    outer.add_child(inner)
    inner.add_child(child)
    outer.layout_children()
    inner.layout_children()

    outer.set_pos(100, 120)
    outer.layout_children()
    inner.layout_children()

    assert child.absolute_rect == (115, 135, 40, 20)


def test_scrollable_layout_clip_matches_padded_viewport():
    layout = VBoxLayout((20, 30, 200, 100), padding=10, scrollable=True)

    assert layout.get_children_clip_rect() == pygame.Rect(30, 40, 164, 80)
    layout.set_scrollbar_visible(False)
    assert layout.get_children_clip_rect() == pygame.Rect(30, 40, 180, 80)


def test_collapsible_layout_height_uses_visible_children_and_body_policy():
    layout = CollapsibleContainer((20, 20, 200, 200), header_height=30, padding=10,
                                   spacing=5, show_body_when_collapsed=False)
    layout.add_child(UIComponent((0, 0, 60, 20)))
    layout.add_child(UIComponent((0, 0, 60, 40)))
    assert layout.get_layout_height() == 115

    layout.toggle(animated=False)

    assert layout.collapsed and layout.get_layout_height() == 30
    layout.toggle(animated=False)
    assert layout.get_layout_height() == 115
