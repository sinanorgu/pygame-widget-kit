import pygame
import pytest

from pygame_widget_kit import UIComponent, UIManager, Widget


def test_add_child_sets_parent_and_updates_absolute_rect():
    parent = UIComponent((10, 20, 200, 200))
    child = UIComponent((3, 4, 20, 30))

    parent.add_child(child)

    assert parent.children == [child]
    assert child.parent is parent
    assert child.rect == (3, 4, 20, 30)
    assert child.absolute_rect == (13, 24, 20, 30)


@pytest.mark.parametrize("bind_before_children", [True, False])
def test_manager_is_propagated_through_existing_and_new_subtrees(bind_before_children):
    root = Widget((10, 20, 300, 300))
    parent = Widget((5, 7, 100, 100))
    child = UIComponent((2, 3, 10, 10))
    parent.add_child(child)
    if bind_before_children:
        manager = UIManager(root)
        root.add_child(parent)
    else:
        root.add_child(parent)
        manager = UIManager(root)

    assert root.ui_manager is manager
    assert parent.ui_manager is manager
    assert child.ui_manager is manager
    assert child.absolute_rect == (17, 30, 10, 10)


def test_set_pos_moves_all_descendants_without_changing_local_coordinates(root):
    parent = Widget((20, 30, 200, 200))
    nested = Widget((5, 6, 100, 100))
    child = UIComponent((7, 8, 10, 10))
    root.add_child(parent)
    parent.add_child(nested)
    nested.add_child(child)

    parent.set_pos(100, 120)

    assert nested.rect == (5, 6, 100, 100)
    assert child.rect == (7, 8, 10, 10)
    assert child.absolute_rect == (112, 134, 10, 10)


@pytest.mark.parametrize("pos,inside", [
    ((11, 21), True), ((39, 59), True), ((9, 21), False),
    ((40, 30), False), ((20, 60), False), ((10, 30), True),
    ((20, 20), True), ((10, 20), True),
])
def test_rectangle_boundaries_follow_pygame_half_open_coordinates(pos, inside):
    component = UIComponent((10, 20, 30, 40))

    assert component.is_in_rect(pos) is inside


@pytest.mark.parametrize("rect", [(10, 10, 0, 20), (10, 10, 20, 0)])
def test_empty_rectangles_are_never_hit(rect):
    assert not UIComponent(rect).is_in_rect((10, 10))


def test_default_state_and_focus_lifecycle():
    component = UIComponent((0, 0, 10, 10))
    assert component.visible and component.enabled
    assert not component.hovered and not component.focused and not component.active

    component.on_focus()
    assert component.focused
    component.on_blur()
    assert not component.focused


@pytest.mark.parametrize("attribute", ["visible", "enabled"])
def test_unavailable_component_does_not_gain_hover(attribute):
    component = UIComponent((0, 0, 10, 10))
    setattr(component, attribute, False)

    component.set_hover(True)

    assert not component.hovered


def test_clearing_parent_hover_clears_descendants():
    parent = UIComponent((0, 0, 100, 100))
    child = UIComponent((1, 1, 10, 10))
    parent.add_child(child)
    child.set_hover(True)

    parent.set_hover(False)

    assert not parent.hovered and not child.hovered


def test_child_clipping_intersects_and_restores_the_surface_clip(surface):
    parent = Widget((20, 20, 40, 40))
    parent.clip_children = True
    child = UIComponent((0, 0, 80, 80), color=(200, 0, 0), border_color=None)
    parent.add_child(child)
    surface.fill((0, 0, 0))
    surface.set_clip((25, 25, 60, 60))
    previous = surface.get_clip()

    parent.draw(surface)

    assert surface.get_clip() == previous
    assert surface.get_at((30, 30))[:3] == (200, 0, 0)
    assert surface.get_at((65, 30))[:3] == (0, 0, 0)
    assert surface.get_at((22, 30))[:3] == (0, 0, 0)


def test_invisible_parent_does_not_draw_children(surface):
    parent = Widget((20, 20, 40, 40))
    parent.add_child(UIComponent((0, 0, 20, 20), color=(255, 0, 0)))
    parent.visible = False
    surface.fill((0, 0, 0))

    parent.draw(surface)

    assert surface.get_at((25, 25))[:3] == (0, 0, 0)


def test_drawing_uses_child_z_order(surface):
    parent = Widget((0, 0, 200, 200))
    parent.add_child(UIComponent((10, 10, 50, 50), z_index=5, color=(255, 0, 0), border_color=None))
    parent.add_child(UIComponent((10, 10, 50, 50), z_index=1, color=(0, 255, 0), border_color=None))

    parent.draw(surface)

    assert surface.get_at((30, 30))[:3] == (255, 0, 0)
