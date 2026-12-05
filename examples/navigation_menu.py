"""Run with: python examples/navigation_menu.py (after an editable install)."""

import pygame

from pygame_widget_kit import (
    Button, NavigationConfig, Select, Slider, Text, TextInput, ToggleButton,
    UIManager, VBoxLayout, Widget,
)


def main():
    pygame.init()
    screen = pygame.display.set_mode((800, 640))
    pygame.display.set_caption("Keyboard / gamepad menu")
    clock = pygame.time.Clock()
    root = Widget((0, 0, 800, 640))
    ui = UIManager(root, navigation_enabled=True,
                   navigation_config=NavigationConfig(wrap=True))

    root.add_child(Text("Keyboard / gamepad menu", pos=(32, 20), text_color=(235, 240, 255)))
    root.add_child(Text("Arrows / D-pad: move   Enter / south: select   Esc / east: back",
                        pos=(32, 58), text_color=(190, 205, 225), font_size=20))
    status = Text("Ready", pos=(32, 590), text_color=(190, 220, 255), font_size=20)
    root.add_child(status)

    menu = VBoxLayout((32, 105, 360, 460), spacing=16, padding=8, scrollable=True)
    root.add_child(menu)
    for label in ("Play", "Continue", "Settings", "Credits"):
        button = Button(label, size=(280, 40), padding=(12, 6))
        button.click_bind(status.set_text, label + " selected")
        menu.add_child(button)
    volume = Slider(size=(280, 28), value=50, step=5)
    volume.change_bind(lambda: status.set_text("Volume: {:.0f}".format(volume.value)))
    menu.add_child(volume)
    difficulty = Select((0, 0, 280, 34), ["Easy", "Normal", "Hard"], default_index=1)
    menu.add_child(difficulty)
    name = TextInput((0, 0, 280, 40), initial_text="Player", allow_multiline=False)
    menu.add_child(name)
    toggle = ToggleButton()
    toggle.bind_on_toggle(lambda: status.set_text("Enabled: {}".format(toggle.state)))
    menu.add_child(toggle)
    ui.set_focus(menu.children[0])

    root.add_child(Text("Volume: left / right", pos=(425, 130), text_color=(210, 220, 235), font_size=22))
    root.add_child(Text("Name: Enter to edit", pos=(425, 170), text_color=(210, 220, 235), font_size=22))
    root.add_child(Text("Enter saves; Esc cancels", pos=(425, 205), text_color=(210, 220, 235), font_size=22))
    root.add_child(Text("F2: enable / disable navigation", pos=(425, 260), text_color=(210, 220, 235), font_size=20))

    running = True
    try:
        while running:
            dt = clock.tick(60) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
                    ui.navigation_enabled = not ui.navigation_enabled
                    status.set_text("Navigation: {}".format(ui.navigation_enabled))
                elif not ui.handle_event(event):
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                        status.set_text("Back to game (application handles unconsumed Cancel)")
            ui.update(dt)
            screen.fill((28, 34, 48))
            ui.draw(screen)
            pygame.display.flip()
    finally:
        ui.close()
        pygame.quit()


if __name__ == "__main__":
    main()
