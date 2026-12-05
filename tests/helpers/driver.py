"""Send genuine Pygame events through the public UIManager entry point."""

from contextlib import contextmanager

import pygame


class FakeClock:
    def __init__(self):
        self.elapsed = 0.0

    def advance(self, dt):
        if dt < 0:
            raise ValueError("dt must be nonnegative")
        self.elapsed += dt

    def time(self):
        # Start well beyond the multi-click interval, even on the first click.
        return 1000.0 + self.elapsed

    def get_ticks(self):
        return round(self.elapsed * 1000)


MODIFIER_KEYS = {
    pygame.K_LCTRL: pygame.KMOD_LCTRL,
    pygame.K_RCTRL: pygame.KMOD_RCTRL,
    pygame.K_LSHIFT: pygame.KMOD_LSHIFT,
    pygame.K_RSHIFT: pygame.KMOD_RSHIFT,
    pygame.K_LALT: pygame.KMOD_LALT,
    pygame.K_RALT: pygame.KMOD_RALT,
    pygame.K_LMETA: pygame.KMOD_LMETA,
    pygame.K_RMETA: pygame.KMOD_RMETA,
}


class InputState:
    def __init__(self):
        self.pos = (0, 0)
        self.buttons = [False] * 5
        self.mods = pygame.KMOD_NONE

    def get_pressed(self, num_buttons=3):
        if num_buttons not in (3, 5):
            raise ValueError("num_buttons must be 3 or 5")
        return tuple(self.buttons[:num_buttons])


def widget_center(widget):
    return pygame.Rect(widget.absolute_rect).center


class UIDriver:
    def __init__(self, manager, surface, input_state, clock):
        self.manager = manager
        self.surface = surface
        self.input = input_state
        self.clock = clock

    def dispatch(self, event):
        """Synchronize global input before handing the event to the framework."""
        if hasattr(event, "pos"):
            self.input.pos = tuple(event.pos)
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            if 1 <= event.button <= 3:
                self.input.buttons[event.button - 1] = event.type == pygame.MOUSEBUTTONDOWN
        if hasattr(event, "mod"):
            self.input.mods = event.mod
        self.last_consumed = self.manager.handle_event(event)
        return event

    def move_mouse(self, pos):
        old_x, old_y = self.input.pos
        return self.dispatch(pygame.event.Event(
            pygame.MOUSEMOTION, pos=tuple(pos), rel=(pos[0] - old_x, pos[1] - old_y),
            buttons=self.input.get_pressed(), mod=self.input.mods,
        ))

    def mouse_down(self, pos=None, button=1):
        pos = self.input.pos if pos is None else pos
        self.move_mouse(pos)
        return self.dispatch(pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=tuple(pos), button=button, mod=self.input.mods,
        ))

    def mouse_up(self, pos=None, button=1):
        pos = self.input.pos if pos is None else pos
        self.move_mouse(pos)
        return self.dispatch(pygame.event.Event(
            pygame.MOUSEBUTTONUP, pos=tuple(pos), button=button, mod=self.input.mods,
        ))

    def click(self, pos, button=1):
        self.mouse_down(pos, button)
        self.mouse_up(pos, button)

    def right_click(self, pos):
        self.click(pos, button=3)

    def click_widget(self, widget, button=1):
        self.click(widget_center(widget), button)

    def hover_widget(self, widget):
        self.move_mouse(widget_center(widget))

    def hover(self, pos):
        self.move_mouse(pos)

    def drag(self, start, end, steps=5, dt=0.016, button=1):
        if steps < 1:
            raise ValueError("steps must be positive")
        self.mouse_down(start, button)
        self.frame(dt)
        for step in range(1, steps + 1):
            fraction = step / steps
            self.move_mouse(tuple(round(a + (b - a) * fraction) for a, b in zip(start, end)))
            self.frame(dt)
        self.mouse_up(end, button)
        self.frame(dt)

    def scroll(self, y, pos=None, x=0, legacy=False):
        if pos is not None:
            self.move_mouse(pos)
        if legacy:
            for _ in range(abs(y)):
                self.click(self.input.pos, button=4 if y > 0 else 5)
        else:
            self.dispatch(pygame.event.Event(pygame.MOUSEWHEEL, x=x, y=y, flipped=False))

    def key_down(self, key, unicode="", mods=None):
        next_mods = self.input.mods if mods is None else mods
        next_mods |= MODIFIER_KEYS.get(key, 0)
        return self.dispatch(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=unicode, mod=next_mods))

    def key_up(self, key, mods=None):
        next_mods = self.input.mods if mods is None else mods
        next_mods &= ~MODIFIER_KEYS.get(key, 0)
        return self.dispatch(pygame.event.Event(pygame.KEYUP, key=key, unicode="", mod=next_mods))

    def press_key(self, key, unicode="", mods=None):
        previous_mods = self.input.mods
        try:
            self.key_down(key, unicode, mods)
            self.key_up(key)
        finally:
            self.input.mods = previous_mods

    @contextmanager
    def modifiers(self, mods):
        previous_mods = self.input.mods
        self.input.mods |= mods
        try:
            yield
        finally:
            self.input.mods = previous_mods

    def type_text(self, text):
        """The current public input API consumes KEYDOWN.unicode, not TEXTINPUT."""
        for char in text:
            if char in ("\n", "\r"):
                self.press_key(pygame.K_RETURN, unicode="\r")
            elif char == "\t":
                self.press_key(pygame.K_TAB, unicode="\t")
            else:
                self.press_key(ord(char.lower()) if char.isascii() else 0, unicode=char)

    def text_input(self, text):
        return self.dispatch(pygame.event.Event(pygame.TEXTINPUT, text=text))

    def joystick_button(self, button, pressed=True, instance_id=1):
        return self.dispatch(pygame.event.Event(
            pygame.JOYBUTTONDOWN if pressed else pygame.JOYBUTTONUP,
            instance_id=instance_id, button=button,
        ))

    def joystick_axis(self, axis, value, instance_id=1):
        return self.dispatch(pygame.event.Event(
            pygame.JOYAXISMOTION, instance_id=instance_id, axis=axis, value=value,
        ))

    def joystick_hat(self, value, instance_id=1, hat=0):
        return self.dispatch(pygame.event.Event(
            pygame.JOYHATMOTION, instance_id=instance_id, hat=hat, value=value,
        ))

    def controller_button(self, button, pressed=True, instance_id=1):
        return self.dispatch(pygame.event.Event(
            pygame.CONTROLLERBUTTONDOWN if pressed else pygame.CONTROLLERBUTTONUP,
            instance_id=instance_id, button=button,
        ))

    def controller_axis(self, axis, value, instance_id=1):
        return self.dispatch(pygame.event.Event(
            pygame.CONTROLLERAXISMOTION, instance_id=instance_id, axis=axis, value=value,
        ))

    def update(self, dt=0.016):
        self.clock.advance(dt)
        self.manager.update(dt)

    def frame(self, dt=0.016):
        self.update(dt)
        self.surface.fill((250, 250, 250))
        self.manager.root.draw(self.surface)
        return self.surface

    def pump_events(self):
        for event in pygame.event.get():
            self.dispatch(event)
