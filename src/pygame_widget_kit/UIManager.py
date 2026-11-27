import pygame

from .Animation import AnimationManager
from .UIComponent import UIComponent


class UIManager:
    def __init__(self, root):
        self.root = root
        self.focused = None
        self.active = None
        self.modal = None
        self._hovered = None
        self.animation_manager = AnimationManager()
        self._bind_manager(root)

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

    def _set_focus(self, target):
        if self.focused is target:
            return
        previous = self.focused
        self.focused = None
        if previous is not None:
            previous.on_blur()
        self.focused = target
        if target is not None:
            target.on_focus()

    def _release_capture(self):
        target = self.active
        self.active = None
        if target is not None:
            target.active = False
        return target

    def _close_modal(self):
        modal = self.modal
        if modal is not None:
            self._release_capture()
            if hasattr(modal, "close"):
                modal.close()
            if self.modal is modal:
                self.modal = None

    def _validate_state(self):
        if self.modal is not None and not self._is_available(self.modal):
            self._close_modal()
        if self.focused is not None and not self._can_receive_input(self.focused):
            self._set_focus(None)
        if self.active is not None and not self._can_receive_input(self.active):
            self._release_capture()
        if self._hovered is not None and not self._can_receive_input(self._hovered):
            self._hovered.hovered = False
            self._hovered = None

    @staticmethod
    def _dispatch_scroll(target, event):
        while target is not None:
            if getattr(target, "scrollable", False):
                target.handle_event(event)
                return
            target = target.parent

    def handle_event(self, event: pygame.event.Event):
        self._validate_state()
        root = self.modal if self.modal is not None else self.root

        if event.type == pygame.MOUSEBUTTONDOWN:
            target = self.hit_test(root, event.pos)
            button = getattr(event, "button", None)
            if button in (4, 5):
                if target is not None:
                    self._dispatch_scroll(target, event)
                return

            if self.modal is not None and target is None:
                self._close_modal()
                return

            if button == 1:
                self._release_capture()
                self._set_focus(target)
                if target is not None:
                    self.active = target
                    target.active = True
                    target.handle_event(event)
            elif button == 3 and target is not None:
                # Context-menu callbacks may change focus themselves.
                self._set_focus(target)
                target.handle_event(event)
            return

        if event.type == pygame.MOUSEWHEEL:
            target = self.hit_test(root, pygame.mouse.get_pos())
            if target is not None:
                self._dispatch_scroll(target, event)
            return

        if event.type == pygame.MOUSEBUTTONUP:
            if getattr(event, "button", None) == 1:
                target = self._release_capture()
                if target is not None:
                    target.handle_event(event)
                    if (self._can_receive_input(target)
                            and target.is_in_rect(event.pos)
                            and self._point_is_visible(target, event.pos)):
                        target.on_click(event)
            return

        if event.type == pygame.MOUSEMOTION:
            self._handle_hover(event.pos)
            if self.active is not None:
                self.active.handle_event(event)
            return

        if event.type in (pygame.KEYDOWN, pygame.KEYUP):
            if self.focused is not None:
                self.focused.handle_event(event)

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
        self._validate_state()
        self.animation_manager.update(dt)
