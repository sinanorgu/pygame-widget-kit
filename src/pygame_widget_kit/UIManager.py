import pygame
import math

from .Animation import AnimationManager
from .UIComponent import UIComponent
from .Navigation import UIAction, NavigationConfig, FocusNavigation
from .Input import NavigationInput


class UIManager:
    def __init__(self, root, navigation_enabled=False, navigation_config=None):
        self.root = root
        self.focused = None
        self.active = None
        self._modal = None
        self._modal_stack = []
        self._hovered = None
        self.navigation_config = navigation_config if navigation_config is not None else NavigationConfig()
        self._navigation_enabled = False
        self.focus_visible = False
        self._focus_source = "pointer"
        self._navigation_press = None
        self._window_focused = True
        self.navigation = FocusNavigation(self)
        self.navigation_input = NavigationInput(self)
        self.animation_manager = AnimationManager()
        self._bind_manager(root)
        self.set_navigation_enabled(navigation_enabled)

    @property
    def navigation_enabled(self):
        return self._navigation_enabled

    @navigation_enabled.setter
    def navigation_enabled(self, value):
        self.set_navigation_enabled(value)

    def set_navigation_enabled(self, enabled):
        enabled = bool(enabled)
        if enabled == self._navigation_enabled:
            return
        self._navigation_enabled = enabled
        self.focus_visible = False
        if enabled:
            self.navigation_input.start()
            if self.focused is not None and hasattr(self.focused, "begin_edit"):
                self.focused.begin_edit()
        else:
            self.navigation_input.close()

            def finish_editing(component):
                if (getattr(component, "editing", False)
                        or getattr(component, "edit_session", None) is not None):
                    end_edit = getattr(component, "end_edit", None)
                    if end_edit is not None:
                        end_edit()
                for child in component.children:
                    finish_editing(child)

            finish_editing(self.root)

    @property
    def modal(self):
        return self._modal

    @modal.setter
    def modal(self, component):
        if component is None:
            self.pop_modal()
        elif component is not self._modal:
            self.push_modal(component)

    def push_modal(self, component, initial_focus=None):
        if self.navigation_enabled and not self._is_available(component):
            raise ValueError("Modal must be attached to this manager and available")
        if component is self._modal:
            return
        if any(frame[0] is component for frame in self._modal_stack):
            raise ValueError("Modal is already on the stack")
        self._modal_stack.append((component, self.focused, getattr(self.focused, "editing", False)))
        self._modal = component
        self._clear_navigation_press()
        if self.navigation_enabled:
            self._release_capture()
            self.prepare_layout()
            candidates = self.navigation.candidates()
            target = initial_focus or component.default_focus
            if target not in candidates:
                target = candidates[0] if candidates else None
            self._set_focus(target, preserve_edit=True)
            if target is not None:
                self.ensure_visible(target)

    def pop_modal(self, component=None):
        if not self._modal_stack:
            self._modal = None
            return False
        if component is not None and component is not self._modal:
            return False
        _, previous, was_editing = self._modal_stack.pop()
        self._modal = self._modal_stack[-1][0] if self._modal_stack else None
        self._clear_navigation_press()
        if self.navigation_enabled:
            self._release_capture()
            self.prepare_layout()
            if previous is None or not self.navigation.eligible(previous):
                if getattr(previous, "edit_session", None) is not None:
                    previous.end_edit()
                candidates = self.navigation.candidates()
                previous = candidates[0] if candidates else None
                was_editing = False
            self._set_focus(previous)
            if previous is not None:
                if was_editing and getattr(previous, "edit_session", None) is not None:
                    previous.begin_edit()
                self.ensure_visible(previous)
        return True

    def prepare_layout(self):
        """Make geometry usable before the first draw and after tree changes."""
        def visit(component):
            if not component.visible:
                return
            layout = getattr(component, "layout_children", None)
            if layout is not None:
                layout()
            for child in component.children:
                visit(child)
        visit(self.root)

    def ensure_visible(self, component):
        parent = component.parent
        while parent is not None:
            ensure = getattr(parent, "ensure_visible", None)
            if ensure is not None:
                ensure(component)
            parent = parent.parent

    def set_focus(self, component, source="navigation"):
        self.prepare_layout()
        if component is not None and not self.navigation.eligible(component):
            return False
        if component is not None and self.navigation_enabled:
            parent = component.parent
            while parent is not None:
                parent.reveal_for_navigation()
                parent = parent.parent
            self.prepare_layout()
            if not self.navigation.eligible(component):
                return False
        self._focus_source = source
        self.focus_visible = source != "pointer" and self.navigation_enabled
        self._set_focus(component)
        if component is not None:
            self.ensure_visible(component)
        return True

    def _has_navigation_context(self):
        return self.modal is not None or bool(self.navigation.candidates())

    def _clear_navigation_press(self):
        if self._navigation_press is not None:
            self._navigation_press._navigation_pressed = False
            self._navigation_press = None

    def handle_action(self, action):
        """Dispatch a semantic action; return whether the UI owns it."""
        if not self.navigation_enabled or not self._window_focused:
            return False
        action = UIAction(action)
        self.prepare_layout()
        self._validate_state()
        if not self._has_navigation_context():
            return False
        self._focus_source = "navigation"
        self.focus_visible = True
        target = self.focused
        if target is None or not self.navigation.eligible(target):
            if action == UIAction.CANCEL:
                if self.modal is not None:
                    self._close_modal()
                    return True
                return False
            self.navigation.move(UIAction.NEXT)
            return True
        if target.handle_ui_action(action):
            self._validate_state()
            return True
        if action == UIAction.CANCEL:
            if self.modal is not None:
                self._close_modal()
                return True
            return self.navigation.leave()
        if action in NavigationInput.REPEATING:
            self.navigation.move(action)
        # Even at a menu boundary, don't forward navigation to the game.
        return True

    def draw(self, surface):
        """Draw the tree and a clipped focus overlay above custom widgets."""
        self.prepare_layout()
        self.root.draw(surface)
        if self.focused is not None:
            old_clip = surface.get_clip()
            clip = self._ancestor_clip(self.focused)
            if clip is not None:
                surface.set_clip(old_clip.clip(clip))
            self.focused.draw_focus(surface)
            surface.set_clip(old_clip)

    def close(self):
        """Release device handles owned by this manager, without quitting Pygame."""
        self.set_navigation_enabled(False)

    def _bind_manager(self, component):
        # Run widget attachment hooks for prebuilt as well as new subtrees.
        component._set_ui_manager_recursive(self)

    @staticmethod
    def _is_descendant(component, ancestor):
        while component is not None:
            if component is ancestor:
                return True
            component = component.parent
        return False

    def _is_available(self, component):
        while component is not None:
            if not component.visible or not component.enabled:
                return False
            if component is self.root:
                return True
            parent = component.parent
            if parent is None or component not in parent.children:
                return False
            component = parent
        return False

    def _can_receive_input(self, component):
        return self._is_available(component) and (
            self.modal is None or self._is_descendant(component, self.modal)
        )

    def _ancestor_clip(self, component):
        clip = None
        child = component
        parent = child.parent
        while parent is not None:
            parent_clip = parent._get_child_event_clip_rect(child)
            if parent_clip is not None:
                parent_clip = pygame.Rect(parent_clip)
                clip = parent_clip if clip is None else clip.clip(parent_clip)
            child, parent = parent, parent.parent
        return clip

    def _point_is_visible(self, component, pos):
        clip = self._ancestor_clip(component)
        return clip is None or clip.collidepoint(pos)

    def hit_test(self, component: UIComponent, pos):
        if self.modal is not None and not self._is_descendant(component, self.modal):
            component = self.modal
        if not self._can_receive_input(component):
            return None
        return self._hit_test(component, pos, self._ancestor_clip(component))

    def _hit_test(self, component, pos, clip):
        if not component.visible or not component.enabled:
            return None
        if clip is not None and not clip.collidepoint(pos):
            return None

        # Recursion follows every component subtree. Modal scope is chosen once.
        for child in reversed(sorted(component.children, key=lambda child: child.z_index)):
            child_clip = component._get_child_event_clip_rect(child)
            if child_clip is not None:
                child_clip = pygame.Rect(child_clip)
                child_clip = child_clip if clip is None else child_clip.clip(clip)
            else:
                child_clip = clip
            hit = self._hit_test(child, pos, child_clip)
            if hit is not None:
                return hit

        if getattr(component, "_pointer_events", True) and component.is_in_rect(pos):
            return component
        return None

    def _set_focus(self, target, preserve_edit=False):
        if self.focused is target:
            return
        previous = self.focused
        self._clear_navigation_press()
        self.focused = None
        if previous is not None:
            if not preserve_edit and hasattr(previous, "end_edit"):
                previous.end_edit()
            previous.on_blur()
        self.focused = target
        if target is not None:
            target.on_focus()

    def _release_capture(self, cancel=True):
        target = self.active
        self.active = None
        if target is not None:
            target.active = False
            if cancel:
                target.on_pointer_cancel()
        return target

    def _close_modal(self):
        modal = self.modal
        if modal is not None:
            self._release_capture()
            if hasattr(modal, "close"):
                modal.close()
            if self.modal is modal:
                if self.navigation_enabled:
                    modal.visible = False
                self.modal = None

    def _validate_state(self):
        had_navigation_focus = self.navigation_enabled and self.focus_visible and self.focused is not None
        while self.modal is not None and not self._is_available(self.modal):
            self._close_modal()
        if self.focused is not None and not self._can_receive_input(self.focused):
            self._set_focus(None)
        if self.active is not None and not self._can_receive_input(self.active):
            self._release_capture()
        if self._hovered is not None and not self._can_receive_input(self._hovered):
            self._hovered.hovered = False
            self._hovered = None
        if had_navigation_focus:
            if self.focused is not None and not self.navigation.eligible(self.focused):
                self._set_focus(None)
            if self.focused is None:
                self.navigation.move(UIAction.NEXT)

    @staticmethod
    def _dispatch_scroll(target, event):
        while target is not None:
            if getattr(target, "scrollable", False):
                target.handle_event(event)
                return
            target = target.parent

    def handle_event(self, event: pygame.event.Event):
        if event.type == pygame.WINDOWFOCUSLOST:
            self._window_focused = False
            self.navigation_input.reset()
            self._release_capture()
            return False
        if event.type == pygame.WINDOWFOCUSGAINED:
            self._window_focused = True
            return False
        if self.navigation_enabled:
            self.prepare_layout()
        self._validate_state()
        if self.navigation_enabled and self._window_focused and self.navigation_input.handle_event(event):
            return True
        root = self.modal if self.modal is not None else self.root

        if event.type == pygame.MOUSEBUTTONDOWN:
            target = self.hit_test(root, event.pos)
            button = getattr(event, "button", None)
            if button in (4, 5):
                if target is not None:
                    self._dispatch_scroll(target, event)
                return target is not None

            if self.modal is not None and target is None:
                self._close_modal()
                return True

            if button == 1:
                self._focus_source = "pointer"
                self.focus_visible = False
                self._clear_navigation_press()
                self._release_capture()
                focus_target = target
                if self.navigation_enabled and target is not None:
                    ancestor = target.parent
                    while ancestor is not None:
                        if ancestor.navigation_group:
                            focus_target = ancestor
                            break
                        ancestor = ancestor.parent
                self._set_focus(focus_target)
                if target is not None:
                    if self.navigation_enabled and hasattr(target, "begin_edit"):
                        target.begin_edit()
                    self.active = target
                    target.active = True
                    target.handle_event(event)
            elif button == 3 and target is not None:
                self._focus_source = "pointer"
                self.focus_visible = False
                # Context-menu callbacks may change focus themselves.
                self._set_focus(target)
                target.handle_event(event)
            return target is not None

        if event.type == pygame.MOUSEWHEEL:
            target = self.hit_test(root, pygame.mouse.get_pos())
            if target is not None:
                self._dispatch_scroll(target, event)
            return target is not None

        if event.type == pygame.MOUSEBUTTONUP:
            target = None
            if getattr(event, "button", None) == 1:
                target = self._release_capture(cancel=False)
                if target is not None:
                    target.handle_event(event)
                    if (self._can_receive_input(target)
                            and target.is_in_rect(event.pos)
                            and self._point_is_visible(target, event.pos)):
                        target.on_click(event)
            return target is not None

        if event.type == pygame.MOUSEMOTION:
            self._handle_hover(event.pos)
            if self.active is not None:
                self.active.handle_event(event)
            return self.active is not None or self._hovered is not None

        if event.type in (pygame.KEYDOWN, pygame.KEYUP, pygame.TEXTINPUT):
            if self.focused is not None:
                if (self.navigation_enabled and hasattr(self.focused, "editing")
                        and not self.focused.editing):
                    return False
                if not self._window_focused:
                    return False
                result = self.focused.handle_event(event)
                if self.navigation_enabled and not getattr(self.focused, "accepts_text_input", False):
                    return bool(result)
                return True
        return False

    def _handle_hover(self, pos):
        target = self.hit_test(self.modal if self.modal is not None else self.root, pos)
        if self._hovered is not None:
            self._hovered.hovered = False

        def clear_hover(component):
            component.hovered = False
            for child in component.children:
                clear_hover(child)

        clear_hover(self.root)
        self._hovered = target
        if target is not None:
            target.hovered = True

    def update(self, dt: float):
        if not math.isfinite(dt) or dt < 0:
            raise ValueError("dt must be finite and nonnegative")
        if self.navigation_enabled:
            self.prepare_layout()
        self._validate_state()
        self.animation_manager.update(dt)
        if self.navigation_enabled and self._window_focused:
            self.navigation_input.update(dt)
