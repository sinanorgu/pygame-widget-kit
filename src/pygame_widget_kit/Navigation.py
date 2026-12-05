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
            # Offscreen children of scroll views remain reachable by scrolling.
            if not getattr(parent, "scrollable", False):
                clip = parent._get_child_event_clip_rect(child)
                if clip is not None:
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

        axis = getattr(current.parent, "navigation_axis", None)
        if ((axis == "vertical" and action in (UIAction.UP, UIAction.DOWN))
                or (axis == "horizontal" and action in (UIAction.LEFT, UIAction.RIGHT))):
            siblings = [item for item in current.parent.children if item in candidates]
            step = 1 if action in (UIAction.DOWN, UIAction.RIGHT) else -1
            index = siblings.index(current) + step
            if 0 <= index < len(siblings):
                return manager.set_focus(siblings[index])

        x, y = current.get_navigation_rect().center
        dx, dy = {UIAction.UP: (0, -1), UIAction.DOWN: (0, 1),
                  UIAction.LEFT: (-1, 0), UIAction.RIGHT: (1, 0)}[action]
        ranked = []
        for index, candidate in enumerate(candidates):
            cx, cy = candidate.get_navigation_rect().center
            forward = (cx - x) * dx + (cy - y) * dy
            cross = abs((cx - x) * dy - (cy - y) * dx)
            if candidate is not current and forward > 0:
                # Prefer aligned controls over diagonally closer controls.
                ranked.append((forward + cross * 2, cross, index, candidate))
        if ranked:
            return manager.set_focus(min(ranked, key=lambda item: item[:3])[3])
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
