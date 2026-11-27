"""A real extensible UIComponent which records public lifecycle hooks."""

from pygame_widget_kit import UIComponent


class EventProbe(UIComponent):
    def __init__(self, rect, **kwargs):
        super().__init__(rect, **kwargs)
        self.events = []
        self.clicks = []

    def handle_event(self, event):
        self.events.append(event)

    def on_click(self, event):
        self.clicks.append(event)
