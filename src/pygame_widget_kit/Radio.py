import pygame
from .UIComponent import *
from .Widget import *
from .Button import *

class Radio(Widget):
    def __init__(
        self,
        rect,
        options: list[str],
        default_index=0,
        item_height=24,
        spacing=6,
        z_index=0,
        color=(230, 230, 230),
        border_color=(180, 180, 180),
        check_color=(60, 160, 255),
        text_color=(0, 0, 0),
    ):
        super().__init__(rect, color=None, border_color=None, z_index=z_index)
        self.focusable = True
        self.navigation_group = True

        self.options_text = options
        self.selected_index = default_index
        self._highlighted_index = default_index
        self.editing = False

        self.item_height = item_height
        self.spacing = spacing

        self.color = color
        self.border_color = border_color
        self.check_color = check_color

        self.text_color = text_color

        self.options:list[RadioOption] = []
        self._build_options()

    def _build_options(self):
        y = 0

        for i, text in enumerate(self.options_text):
            opt = RadioOption(
                rect=(0, y, self.rect[2], self.item_height),
                index=i,
                text=text,
                radio=self,
                color=self.color,
                border_color=self.border_color,
                check_color=self.check_color,
                text_color=self.text_color,
            )
            self.options.append(opt)
            self.add_child(opt)
            

            y += self.item_height + self.spacing
    def get_value(self):
        if not self.options_text:
            return None
        return self.options_text[self.selected_index]

    def set_index(self, index):
        if 0 <= index < len(self.options_text):
            self.selected_index = index
            self.end_edit()

    @property
    def highlighted_index(self):
        """Available option being previewed, independent of the saved value."""
        available = [index for index, option in enumerate(self.options)
                     if option.visible and option.enabled]
        if self._highlighted_index in available:
            return self._highlighted_index
        if self.selected_index in available:
            return self.selected_index
        return available[0] if available else None

    def end_edit(self):
        """Discard an unconfirmed preview; the saved selection stays intact."""
        self.editing = False
        self._highlighted_index = self.selected_index

    def on_focus(self):
        super().on_focus()
        self.end_edit()

    def on_blur(self):
        super().on_blur()
        self.end_edit()

    def get_navigation_rect(self):
        index = self.highlighted_index
        if self.focused and self.editing and index is not None:
            return self.options[index].get_navigation_rect()
        return super().get_navigation_rect()

    def handle_event(self, event):
        if not self.visible or not self.enabled:
            return
        for child in self.children:
            child.handle_event(event)

    def handle_ui_action(self, action):
        from .Navigation import UIAction
        if not self.visible or not self.enabled:
            return False
        if action == UIAction.CANCEL and self.editing:
            self.end_edit()
            return True
        if self.editing and action in (UIAction.LEFT, UIAction.RIGHT):
            return True
        if self.editing and action in (UIAction.UP, UIAction.DOWN):
            current = self.highlighted_index
            if current is None:
                return True
            step = 1 if action == UIAction.DOWN else -1
            indices = range(current + step,
                            len(self.options) if step > 0 else -1, step)
            for index in indices:
                option = self.options[index]
                if option.visible and option.enabled:
                    self._highlighted_index = index
                    if self.ui_manager is not None:
                        self.ui_manager.ensure_visible(self)
                    break
            return True
        return super().handle_ui_action(action)

    def activate(self):
        index = self.highlighted_index
        if index is None or not self.visible or not self.enabled:
            return False
        if not self.editing:
            self._highlighted_index = self.selected_index
            self.editing = True
            if self.ui_manager is not None:
                self.ui_manager.ensure_visible(self)
            return True
        return self.options[index].activate()

    def draw(self, surface: pygame.Surface):
        if not self.visible:
            return

        if self.color is not None:
            pygame.draw.rect(surface, self.color, self.absolute_rect, 0)

        self.draw_child(surface)
        self.draw_focus(surface)



            
class RadioOption(Button):
    def __init__(
        self,
        rect,
        index,
        text:str,
        radio:Radio,
        color,
        border_color,
        check_color,
        text_color,
    ):
        

        

        self.radio = radio
        self.index = index
        self.check_color = check_color

        self.circle_radius = rect[3] // 3
        self.circle_center_offset = (self.circle_radius + 4, rect[3] // 2)

        super().__init__(text_str=text,pos = (rect[0],rect[1]),size=(rect[2],rect[3]),text_color = text_color,
                         border_color=border_color,color=color,padding=(self.circle_radius*3,0))


    def draw(self, surface: pygame.Surface):
        if not self.visible:
            return

        x, y, w, h = self.absolute_rect
        cx = x + self.circle_center_offset[0]
        cy = y + self.circle_center_offset[1]

        if self.color is not None:
            pygame.draw.rect(surface, self.color, self.absolute_rect, 0)

        # hover background
        if self.hovered:
            pygame.draw.rect(surface, (60, 60, 60), self.absolute_rect, 0)

        # outer circle
        pygame.draw.circle(surface, self.border_color, (cx, cy), self.circle_radius, 2)

        # inner dot
        if self.radio.selected_index == self.index:
            pygame.draw.circle(surface, self.check_color, (cx, cy), self.circle_radius - 4)

        self.text.draw(surface)
    
    def on_click(self, event):
        self.activate()

    def activate(self):
        if not self.visible or not self.enabled:
            return False
        self.radio.set_index(self.index)
        if self.click_function is not None:
            self.click_function()
        return True
