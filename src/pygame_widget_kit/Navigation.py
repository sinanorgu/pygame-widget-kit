"""Device-independent UI actions and focus traversal."""

from dataclasses import dataclass, field
from enum import Enum
import math

import pygame


__all__ = ["UIAction", "NavigationConfig"]


class UIAction(str, Enum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"
    NEXT = "next"
    PREVIOUS = "previous"
    ACCEPT = "accept"
    CANCEL = "cancel"


def _keyboard_bindings():
    return {
        pygame.K_UP: UIAction.UP, pygame.K_DOWN: UIAction.DOWN,
        pygame.K_LEFT: UIAction.LEFT, pygame.K_RIGHT: UIAction.RIGHT,
        pygame.K_RETURN: UIAction.ACCEPT, pygame.K_KP_ENTER: UIAction.ACCEPT,
        pygame.K_SPACE: UIAction.ACCEPT, pygame.K_ESCAPE: UIAction.CANCEL,
        pygame.K_TAB: UIAction.NEXT,
    }


def _controller_bindings():
    return {
        pygame.CONTROLLER_BUTTON_A: UIAction.ACCEPT,
        pygame.CONTROLLER_BUTTON_B: UIAction.CANCEL,
        pygame.CONTROLLER_BUTTON_DPAD_UP: UIAction.UP,
        pygame.CONTROLLER_BUTTON_DPAD_DOWN: UIAction.DOWN,
        pygame.CONTROLLER_BUTTON_DPAD_LEFT: UIAction.LEFT,
        pygame.CONTROLLER_BUTTON_DPAD_RIGHT: UIAction.RIGHT,
    }


@dataclass
class NavigationConfig:
    keyboard: bool = True
    gamepad: bool = True
    wrap: bool = False
    repeat_delay: float = 0.4
    repeat_interval: float = 0.1
    axis_threshold: float = 0.55
    axis_release_threshold: float = 0.35
    keyboard_bindings: dict = field(default_factory=_keyboard_bindings)
    controller_bindings: dict = field(default_factory=_controller_bindings)
    joystick_bindings: dict = field(default_factory=lambda: {0: UIAction.ACCEPT, 1: UIAction.CANCEL})
    joystick_axes: tuple = (0, 1)
    joystick_hat: int = 0
    controller_id: object = None
    focus_color: tuple = (65, 160, 255)
    focus_width: int = 3
    text_input_events: bool = False

    def __post_init__(self):
        if not 0 <= self.axis_release_threshold < self.axis_threshold <= 1:
            raise ValueError("Axis thresholds must satisfy 0 <= release < press <= 1")
        if (not math.isfinite(self.repeat_delay) or self.repeat_delay < 0
                or not math.isfinite(self.repeat_interval) or self.repeat_interval <= 0):
            raise ValueError("Repeat delay must be nonnegative and interval must be positive")
        if len(self.joystick_axes) != 2 or self.joystick_axes[0] == self.joystick_axes[1]:
            raise ValueError("joystick_axes must contain distinct horizontal and vertical axes")
        if self.focus_width < 1:
            raise ValueError("focus_width must be positive")


class FocusNavigation:
    def __init__(self, manager):
        self.manager = manager

    def eligible(self, component):
        manager = self.manager
        if not component.focusable or not manager._can_receive_input(component):
            return False
        if component is manager.modal and getattr(component, "navigation_skip_self_when_modal", False):
            return False
        rect = component.get_navigation_rect()
        if rect.width <= 0 or rect.height <= 0:
            return False
        child, parent = component, component.parent
        while parent is not None:
            if parent.navigation_group or getattr(parent, "collapsed", False):
                return False
            clip = parent._get_child_navigation_clip_rect(child)
            if clip is not None:
                clip = pygame.Rect(clip)
                if getattr(parent, "scrollable", False):
                    # Project the target through this scroll view before
                    # checking outer clips (e.g. a column inside a page).
                    delta = 0
                    if rect.height > clip.height or rect.top < clip.top:
                        delta = rect.top - clip.top
                    elif rect.bottom > clip.bottom:
                        delta = rect.bottom - clip.bottom
                    scroll = getattr(parent, "_scroll_y", 0)
                    maximum = getattr(parent, "_max_scroll", 0)
                    delta = max(-scroll, min(delta, maximum - scroll))
                    rect.move_ip(0, -round(delta))
                rect = rect.clip(clip)
                if rect.width <= 0 or rect.height <= 0:
                    return False
            child, parent = parent, parent.parent
        return True

    def candidates(self):
        result = []

        def visit(component):
            if not component.visible or not component.enabled:
                return
            if self.eligible(component):
                result.append(component)
            if component.navigation_group or getattr(component, "collapsed", False):
                return
            for child in component.children:
                visit(child)

        visit(self.manager.modal or self.manager.root)
        return sorted(result, key=lambda item: item.tab_index)

    def _entry(self, component, action, candidates, origin=None):
        """Choose an entry into a sibling branch without skipping its header."""
        if not component.visible or not component.enabled:
            return None
        if component in candidates and not (
                action == UIAction.UP and getattr(component, "navigation_axis", None) == "vertical"):
            return component
        children = component.children
        if action in (UIAction.UP, UIAction.LEFT):
            children = reversed(children)
        targets = [self._entry(child, action, candidates, origin) for child in children]
        targets = [target for target in targets if target is not None]
        if targets:
            vertical = action in (UIAction.UP, UIAction.DOWN)
            cross_axis = "horizontal" if vertical else "vertical"
            if origin is not None and getattr(component, "navigation_axis", None) == cross_axis:
                coordinate = 0 if vertical else 1
                position = origin.get_navigation_rect().center[coordinate]
                return min(targets, key=lambda target: abs(target.get_navigation_rect().center[coordinate] - position))
            return targets[0]
        return component if component in candidates else None

    def enter(self, component):
        """Enter a container at its first eligible control, in tree order."""
        self.manager.prepare_layout()
        candidates = self.candidates()
        for child in component.children:
            target = self._entry(child, UIAction.DOWN, candidates)
            if target is not None:
                return self.manager.set_focus(target)
        return False

    def leave(self):
        """Return to the nearest enclosing section within the active scope."""
        scope = self.manager.modal or self.manager.root
        component = self.manager.focused
        if component is scope:
            return False
        parent = component.parent if component is not None else None
        while parent is not None:
            if getattr(parent, "navigation_section", False) and self.eligible(parent):
                return self.manager.set_focus(parent)
            if parent is scope:
                break
            parent = parent.parent
        return False

    def _structured_target(self, current, action, candidates):
        """Walk layout branches; an exhausted column must not jump columns."""
        vertical = action in (UIAction.UP, UIAction.DOWN)
        axis = "vertical" if vertical else "horizontal"
        forward = action in (UIAction.DOWN, UIAction.RIGHT)
        scope = self.manager.modal or self.manager.root
        boundary = None
        in_vertical_layout = False
        if action == UIAction.DOWN and getattr(current, "navigation_axis", None) == "vertical":
            for child in current.children:
                target = self._entry(child, action, candidates)
                if target is not None:
                    return True, target
        node = current
        while node is not scope and node.parent is not None:
            parent = node.parent
            parent_axis = getattr(parent, "navigation_axis", None)
            in_vertical_layout = in_vertical_layout or parent_axis == "vertical"
            if parent_axis is None and parent is not scope and boundary is None:
                branch = [item for item in candidates if self.manager._is_descendant(item, parent)]
                target = self._spatial_target(current, action, branch)
                if target is not None:
                    return True, target
            if parent_axis == axis:
                boundary = parent
                index = parent.children.index(node)
                siblings = parent.children[index + 1:] if forward else reversed(parent.children[:index])
                # Headers have no preferred column; controls retain alignment
                # when moving between horizontal rows or vertical columns.
                origin = None if getattr(current, "navigation_section", False) and vertical else current
                for sibling in siblings:
                    target = self._entry(sibling, action, candidates, origin)
                    if target is not None:
                        return True, target
                if action == UIAction.UP and parent in candidates:
                    return True, parent
            if (action == UIAction.LEFT and not getattr(current, "navigation_section", False)
                    and getattr(parent, "navigation_section", False) and parent in candidates):
                return True, parent
            node = parent
        if boundary is not None:
            target = self._entry(boundary, action, candidates, current) if self.manager.navigation_config.wrap else None
            return True, target
        if not vertical and in_vertical_layout and not getattr(current, "navigation_section", False):
            return True, None
        return False, None

    def _spatial_entries(self, current, action, candidates):
        if action in (UIAction.LEFT, UIAction.RIGHT) and getattr(current, "navigation_section", False):
            # Section arrows navigate between neighboring branches, not into
            # their contents or back to an ancestor header.
            entries = []
            for candidate in candidates:
                if (self.manager._is_descendant(candidate, current)
                        or self.manager._is_descendant(current, candidate)):
                    continue
                parent = candidate.parent
                while parent is not None:
                    if parent in candidates and getattr(parent, "navigation_section", False):
                        break
                    parent = parent.parent
                if parent is None:
                    entries.append(candidate)
            return entries
        return candidates

    def _spatial_target(self, current, action, candidates):
        candidates = self._spatial_entries(current, action, candidates)
        x, y = current.get_navigation_rect().center
        dx, dy = {UIAction.UP: (0, -1), UIAction.DOWN: (0, 1),
                  UIAction.LEFT: (-1, 0), UIAction.RIGHT: (1, 0)}[action]
        ranked = []
        for index, candidate in enumerate(candidates):
            cx, cy = candidate.get_navigation_rect().center
            forward = (cx - x) * dx + (cy - y) * dy
            cross = abs((cx - x) * dy - (cy - y) * dx)
            if candidate is not current and forward > 0:
                ranked.append((forward + cross * 2, cross, index, candidate))
        return min(ranked, key=lambda item: item[:3])[3] if ranked else None

    def move(self, action):
        manager = self.manager
        manager.prepare_layout()
        candidates = self.candidates()
        if not candidates:
            return False
        current = manager.focused
        if current not in candidates:
            default = getattr(manager.modal or manager.root, "default_focus", None)
            target = default if default in candidates else candidates[0]
            return manager.set_focus(target)

        neighbor = current.navigation_neighbors.get(action)
        if neighbor in candidates:
            return manager.set_focus(neighbor)
        if action in (UIAction.NEXT, UIAction.PREVIOUS):
            step = 1 if action == UIAction.NEXT else -1
            index = candidates.index(current) + step
            if manager.navigation_config.wrap:
                index %= len(candidates)
            if 0 <= index < len(candidates):
                return manager.set_focus(candidates[index])
            return False

        structured, target = self._structured_target(current, action, candidates)
        if structured:
            return manager.set_focus(target) if target is not None else False

        candidates = self._spatial_entries(current, action, candidates)
        x, y = current.get_navigation_rect().center
        dx, dy = {UIAction.UP: (0, -1), UIAction.DOWN: (0, 1),
                  UIAction.LEFT: (-1, 0), UIAction.RIGHT: (1, 0)}[action]
        target = self._spatial_target(current, action, candidates)
        if target is not None:
            return manager.set_focus(target)
        if manager.navigation_config.wrap:
            others = [candidate for candidate in candidates if candidate is not current]
            if others:
                target = min(others, key=lambda item: (
                    item.get_navigation_rect().centerx * dx + item.get_navigation_rect().centery * dy,
                    abs((item.get_navigation_rect().centerx - x) * dy
                        - (item.get_navigation_rect().centery - y) * dx),
                ))
                return manager.set_focus(target)
        return False
