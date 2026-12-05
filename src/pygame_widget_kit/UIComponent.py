import pygame

class UIComponent:
    def __init__(self, rect, style=None,z_index = 0, color = None, border_color:tuple[int,int,int] = (0,255,0),hover_color = None, color_active=None):
        self.rect = rect    
        self.absolute_rect = rect          
        #self.style = style or {}

        self.parent:UIComponent = None
        self.children:list[UIComponent] = []
        self.ui_manager = None

        self.visible = True
        self.enabled = True

        self.hovered = False
        self.active = False
        self.focused = False
        self.focusable = False
        self.tab_index = 0
        self.navigation_neighbors = {}
        self.navigation_group = False
        self.default_focus = None
        self._navigation_pressed = False
        self.z_index = z_index

        self.border_color = border_color
        self.show_border = True if border_color is not None else False
        if color_active is None:
            self.color_active = tuple(max(c - 40, 0) for c in color) if color is not None else None
        else:
            self.color_active = color_active

        self.color = color

        self.hover_color = hover_color or (tuple(min(c + 30, 255) for c in color) if color is not None else None) 
        self.clip_children = False



    def add_child(self, component:"UIComponent"):
        component.parent = self
        component._set_ui_manager_recursive(self.ui_manager)
        self.children.append(component)
        component.update_absolute_rect()

    def _set_ui_manager_recursive(self, ui_manager):
        self.ui_manager = ui_manager
        for child in self.children:
            child._set_ui_manager_recursive(ui_manager)
    
    def update_absolute_rect(self):
        if self.parent is not None:
            self.absolute_rect = (self.rect[0]+self.parent.absolute_rect[0],
                            self.rect[1]+self.parent.absolute_rect[1],
                            self.rect[2],
                            self.rect[3])
        else:
            self.absolute_rect = self.rect
    
        for child in self.children:
            child.update_absolute_rect()
    
    def set_pos(self,pos_x,pos_y):
        self.rect = (pos_x,pos_y,self.rect[2],self.rect[3])
        self.update_absolute_rect()    

    
    
    def handle_event(self, event):
        pass

    def on_hover(self, is_hover):
        self.hovered = is_hover

    def on_click(self,event):
        pass

    def on_pointer_cancel(self):
        """Clear a drag when capture ends without a normal pointer release."""
        pass

    def activate(self):
        """Perform the component's semantic action without pointer coordinates."""
        return False

    def handle_ui_action(self, action):
        from .Navigation import UIAction
        if action == UIAction.ACCEPT:
            return self.activate() is not False
        return False

    def get_navigation_rect(self):
        return pygame.Rect(self.absolute_rect)

    def draw_focus(self, surface):
        manager = self.ui_manager
        if (manager is not None and manager.navigation_enabled
                and manager.focus_visible and manager.focused is self
                and manager._can_receive_input(self)):
            config = manager.navigation_config
            pygame.draw.rect(surface, config.focus_color, self.get_navigation_rect(), config.focus_width)

    def on_focus(self):
        self.focused = True

    def on_blur(self):
        self.focused = False
    
    def get_children_clip_rect(self):
        if not self.clip_children:
            return None

        return pygame.Rect(
            self.absolute_rect[0],
            self.absolute_rect[1],
            self.absolute_rect[2],
            self.absolute_rect[3],
        )

    def _get_child_event_clip_rect(self, child):
        return self.get_children_clip_rect()

    def _get_child_navigation_clip_rect(self, child):
        return self._get_child_event_clip_rect(child)

    def reveal_for_navigation(self):
        """Prepare this ancestor to display a focused descendant."""
        pass

    def draw_child(self, surface: pygame.Surface):
        clip_rect = self.get_children_clip_rect()
        old_clip = None

        if clip_rect is not None:
            old_clip = surface.get_clip()
            effective_clip = clip_rect.clip(old_clip)
            surface.set_clip(effective_clip)

            if effective_clip.width <= 0 or effective_clip.height <= 0:
                surface.set_clip(old_clip)
                return

        modal = self.ui_manager.modal if self.ui_manager is not None else None

        def draw_order(child):
            # Match modal input priority at every level of the component tree.
            # Otherwise later siblings can paint over dropdown options even
            # though hit testing correctly routes clicks to those options.
            contains_modal = modal is not None and self.ui_manager._is_descendant(modal, child)
            return contains_modal, child.z_index

        for child in sorted(self.children, key=draw_order):
            child.draw(surface)

        if old_clip is not None:
            surface.set_clip(old_clip)

    def is_in_rect(self,pos):
        if self.absolute_rect[0]<=pos[0] < self.absolute_rect[0]+self.absolute_rect[2] and \
            self.absolute_rect[1]<=pos[1] < self.absolute_rect[1]+self.absolute_rect[3]:
            return True
        return False
    

    def set_hover(self,is_hover):
        if self.visible == False or self.enabled==False:
            return
        
        self.hovered = is_hover
        if is_hover == False:
            for child in self.children:
                child.set_hover(False)
        






    def draw(self, surface: pygame.Surface):
        if not self.visible:
            return

        fill_color = self.color

        if not self.enabled:
            if fill_color is not None:
                fill_color = tuple(c // 2 for c in fill_color)

        elif self.active:
            if fill_color is not None and self.color_active is not None:
                fill_color = self.color_active

        elif self.hovered:
            if fill_color is not None:
                fill_color = self.hover_color

        if fill_color is not None:    
            pygame.draw.rect(surface, fill_color, self.absolute_rect, 0)

        if self.show_border:

            border_color = self.color
            

            if self.focused:
                border_color = self.border_color
                
            if border_color:
                pygame.draw.rect(surface, border_color, self.absolute_rect, 2)

        self.draw_child(surface)
        self.draw_focus(surface)
    


        

