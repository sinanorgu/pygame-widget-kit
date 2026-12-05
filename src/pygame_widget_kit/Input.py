"""Translate input without owning Pygame's event queue or global key repeat."""

import pygame

from .Navigation import UIAction


class NavigationInput:
    REPEATING = {UIAction.UP, UIAction.DOWN, UIAction.LEFT, UIAction.RIGHT,
                 UIAction.NEXT, UIAction.PREVIOUS}

    def __init__(self, manager):
        self.manager = manager
        self.held = {}
        self.axes = {}
        self.controllers = set()
        self.devices = {}
        self.owner = None
        self._controller_module = None

    @property
    def config(self):
        return self.manager.navigation_config

    def start(self):
        if not self.config.gamepad or not pygame.get_init():
            return
        try:
            from pygame._sdl2 import controller
            controller.init()
            self._controller_module = controller
        except (ImportError, pygame.error):
            self._controller_module = None
        if not pygame.joystick.get_init():
            pygame.joystick.init()
        for index in range(pygame.joystick.get_count()):
            self._open(index)

    def _open(self, index):
        try:
            joystick = pygame.joystick.Joystick(index)
            instance_id = joystick.get_instance_id()
            if instance_id in self.devices:
                return
            controller = self._controller_module
            if controller is not None and controller.is_controller(index):
                device = controller.Controller(index)
                self.controllers.add(instance_id)
            else:
                device = joystick
                device.init()
            # JOYDEVICEADDED and CONTROLLERDEVICEADDED describe the same device.
            self.devices.setdefault(instance_id, device)
        except (pygame.error, IndexError):
            pass

    def reset(self):
        self.held.clear()
        self.axes.clear()
        self.owner = None
        self.manager._clear_navigation_press()

    def close(self):
        self.reset()
        for device in self.devices.values():
            device.quit()
        self.devices.clear()
        self.controllers.clear()
        # Do not shut down process-wide joystick/controller subsystems.

    def _press(self, token, action):
        if token in self.held:
            return True
        target = self.manager.focused
        if self.manager.handle_action(action):
            if self.manager.navigation_enabled:
                self.held[token] = [action, self.config.repeat_delay]
                if action == UIAction.ACCEPT and target is not None and self.manager.focused is target:
                    self.manager._clear_navigation_press()
                    target._navigation_pressed = True
                    self.manager._navigation_press = target
            return True
        return False

    def _release(self, token):
        entry = self.held.pop(token, None)
        if entry is not None and entry[0] == UIAction.ACCEPT:
            self.manager._clear_navigation_press()
        return entry is not None

    def _claim(self, instance_id):
        if self.config.controller_id is not None:
            return instance_id == self.config.controller_id
        if self.owner is None:
            self.owner = instance_id
        return self.owner == instance_id

    def handle_event(self, event):
        if event.type in (pygame.KEYDOWN, pygame.KEYUP):
            if not self.config.keyboard:
                return False
            token = ("key", event.key)
            if event.type == pygame.KEYUP:
                return self._release(token)
            if token in self.held:
                return True
            focused = self.manager.focused
            if (getattr(focused, "accepts_text_input", False) and focused.editing
                    and event.key != pygame.K_ESCAPE):
                return False
            mods = getattr(event, "mod", 0)
            if mods & (pygame.KMOD_CTRL | pygame.KMOD_ALT | pygame.KMOD_META):
                return False
            action = self.config.keyboard_bindings.get(event.key)
            if action is None:
                return False
            if event.key == pygame.K_TAB and mods & pygame.KMOD_SHIFT:
                action = UIAction.PREVIOUS
            if getattr(event, "repeat", False):
                return self.manager._has_navigation_context()
            return self._press(token, UIAction(action))

        if not self.config.gamepad:
            return False
        if event.type in (pygame.JOYDEVICEADDED, pygame.CONTROLLERDEVICEADDED):
            index = event.device_index
            # Open only once, even when both event families are enabled.
            self._open(index)
            return False
        if event.type in (pygame.JOYDEVICEREMOVED, pygame.CONTROLLERDEVICEREMOVED):
            instance_id = event.instance_id
            device = self.devices.pop(instance_id, None)
            if device is not None:
                device.quit()
            self.controllers.discard(instance_id)
            for token in list(self.held):
                if token[0] != "key" and token[1] == instance_id:
                    self._release(token)
            for key in list(self.axes):
                if key[1] == instance_id:
                    del self.axes[key]
            if self.owner == instance_id:
                self.owner = None
            return False

        controller_events = (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP,
                             pygame.CONTROLLERAXISMOTION)
        joystick_events = (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP,
                           pygame.JOYAXISMOTION, pygame.JOYHATMOTION)
        if event.type not in controller_events + joystick_events:
            return False
        instance_id = getattr(event, "instance_id", getattr(event, "joy", None))
        kind = "controller" if event.type in controller_events else "joystick"
        if kind == "controller":
            self.controllers.add(instance_id)
        elif instance_id in self.controllers:
            owner = self.config.controller_id if self.config.controller_id is not None else self.owner
            return self.manager._has_navigation_context() and (owner is None or owner == instance_id)
        if event.type in (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP,
                          pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
            mapping = self.config.controller_bindings if kind == "controller" else self.config.joystick_bindings
            action = mapping.get(event.button)
            if action is None:
                return False
            token = (kind, instance_id, "button", event.button)
            if event.type in (pygame.CONTROLLERBUTTONUP, pygame.JOYBUTTONUP):
                return self._release(token)
            if not self.manager._has_navigation_context() or not self._claim(instance_id):
                return False
            return self._press(token, UIAction(action))

        if event.type == pygame.JOYHATMOTION:
            if event.hat != self.config.joystick_hat:
                return False
            x, y = event.value
            values = (x, -y)
            key = (kind, instance_id, "hat")
        else:
            horizontal, vertical = ((pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY)
                                    if kind == "controller" else self.config.joystick_axes)
            if event.axis not in (horizontal, vertical):
                return False
            key = (kind, instance_id, "axis")
            values = list(self.axes.get(key, (0.0, 0.0)))
            value = event.value / 32767.0 if kind == "controller" else event.value
            values[0 if event.axis == horizontal else 1] = max(-1.0, min(1.0, value))
        self.axes[key] = tuple(values)
        x, y = values
        token = key
        old = self.held.get(token)
        threshold = self.config.axis_release_threshold if old else self.config.axis_threshold
        if max(abs(x), abs(y)) < threshold:
            return self._release(token)
        if not self.manager._has_navigation_context() or not self._claim(instance_id):
            return False
        if abs(x) > abs(y):
            action = UIAction.RIGHT if x > 0 else UIAction.LEFT
        else:
            action = UIAction.DOWN if y > 0 else UIAction.UP
        if old and old[0] != action:
            self._release(token)
        return self._press(token, action)

    def update(self, dt):
        for token, state in list(self.held.items()):
            if ((token[0] == "key" and not self.config.keyboard)
                    or (token[0] != "key" and (not self.config.gamepad
                        or (self.config.controller_id is not None and token[1] != self.config.controller_id)))):
                self._release(token)
                continue
            if state[0] not in self.REPEATING:
                continue
            state[1] -= dt
            # Cap catch-up work after a long suspended frame.
            count = 0
            while state[1] <= 0 and count < 32 and self.held.get(token) is state:
                self.manager.handle_action(state[0])
                state[1] += self.config.repeat_interval
                count += 1
            if count == 32:
                state[1] = self.config.repeat_interval
