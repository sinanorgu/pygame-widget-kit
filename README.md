# pygame-widget-kit

[![PyPI](https://img.shields.io/pypi/v/pygame-widget-kit.svg)](https://pypi.org/project/pygame-widget-kit/)

A GUI framework built on Pygame. pygame-widget-kit is a retained-mode UI system with a component tree, event routing, focus and modal management, and extensible widgets such as Select/Dropdown and TextInput with mouse-based text selection and clipboard support.

PyPI: https://pypi.org/project/pygame-widget-kit/

## Features

- Retained-mode component tree with nested children
- Event routing with hover, focus, and active state handling
- Modal/dropdown support via `UIManager`
- Opt-in keyboard and gamepad navigation, focus scopes, and text editing sessions
- Built-in widgets: `Button`, `Text`, `Select`, `Radio`, `TextInput`, `Slider`,`TextArea`, `CodeEditor`
- Text input filtering modes (text, number, hex, binary, octal)


## Installation

```bash
pip install pygame-widget-kit
```

Pygame is listed as a dependency (pygame >= 2.0.0). Make sure you call `pygame.init()` before creating widgets.

## Usage

```python

import pygame
from pygame_widget_kit import *


SCREEN_WIDTH = 900
SCREEN_HEIGHT = 720


def update_label_from_input(input_box: TextInput, label: Text):
    label.set_text(f"Label: {input_box.text_value}")


def update_select_label(select: Select, label: Text):
    label.set_text(f"Selected: {select.selected_value}")


def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    clock = pygame.time.Clock()

    root = Widget((0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), border_color=None)
    ui = UIManager(root)

    title = Text("pygame-widget-kit demo", pos=(24, 20), text_color=(0, 0, 0))
    root.add_child(title)

    input_box = TextInput(rect=(24, 70, 220, 36), initial_text="")
    update_button = Button("Update label", pos=(256, 70), size=(160, 36))
    value_label = Text("Label: (empty)", pos=(432, 76), text_color=(0, 0, 0))
    update_button.click_bind(update_label_from_input, input_box, value_label)

    root.add_child(input_box)
    root.add_child(update_button)
    root.add_child(value_label)

    input_types_title = Text("input types:", pos=(24, 150), text_color=(0, 0, 0))
    root.add_child(input_types_title)

    input_rows = [
        ("Allow all:", ALLOW_ALL_CHARS),
        ("Text only:", TEXT_ONLY),
        ("Number only:", NUMBER_ONLY),
        ("Hex only:", HEX_ONLY),
        ("Binary only:", BINARY_ONLY),
    ]

    input_label_x = 24
    input_box_x = 200
    input_row_y = 190
    input_row_gap = 44

    for index, (label_text, mode) in enumerate(input_rows):
        row_y = input_row_y + index * input_row_gap
        row_label = Text(label_text, pos=(input_label_x, row_y + 6), text_color=(0, 0, 0))
        row_input = TextInput(rect=(input_box_x, row_y, 240, 34), allowed_char_mode=mode)
        root.add_child(row_label)
        root.add_child(row_input)

    select_label = Text("Select:", pos=(24, 430), text_color=(0, 0, 0))
    select = Select(
        rect=(100, 424, 160, 32),
        options=["Easy", "Hard", "Expert"],
        default_index=0,
        z_index=2
    )
    select_value = Text("Selected: Easy", pos=(280, 430), text_color=(0, 0, 0))
    select.bind_on_option_chance(update_select_label, select, select_value)

    root.add_child(select_label)
    root.add_child(select)
    root.add_child(select_value)

    radio_label = Text("Radio:", pos=(24, 490), text_color=(0, 0, 0))
    radio = Radio(
        (100, 486, 150, 28),
        options=["OPTION A","OPTION B","OPTION C"],
        default_index=0,
    )
    radio_value = Text("Radio: A", pos=(280, 490), text_color=(0, 0, 0))

    root.add_child(radio_label)
    root.add_child(radio)
    root.add_child(radio_value)

    radio_last_value = radio.get_value()
    slider = Slider((20,580),size=(500,20),min_value=50,max_value=2000)
    slider_value = Text("Sider Value", pos=(20, 600), text_color=(0, 0, 0))
    slider.change_bind(update_slider_label,slider,slider_value)
    
    root.add_child(slider)
    root.add_child(slider_value)

    

    running = True
    while running:
        clock.tick(60)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            ui.handle_event(event)

        current_radio_value = radio.get_value()
        if current_radio_value != radio_last_value:
            radio_value.set_text(f"Radio: {current_radio_value}")
            radio_last_value = current_radio_value

        screen.fill((250, 250, 250))
        root.draw(screen)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()



```

## Usage notes

- Use `UIManager` to handle events and manage focus/active state.
- Call `root.add_child(...)` to build a component tree. Child positions are relative to their parent.
- `TextInput` handles caret blink in `draw`, so you only need to call `draw` each frame.
- `Select` uses modal behavior through `UIManager`; clicks outside the dropdown close it.
- `Select` expects `options` as a list of strings and exposes `selected_value`.
- `Radio` expects `options` as a list of `(label, value)` tuples and exposes `get_value()`.

## Keyboard and gamepad navigation

Navigation is **disabled by default**. Existing `UIManager(root)` applications
keep their mouse and text-entry behavior. Enable the additional controls with:

```python
ui = UIManager(root, navigation_enabled=True)

# Optional configuration; key/button maps belong to each manager.
config = NavigationConfig(
    keyboard=True,
    gamepad=True,
    wrap=False,
    repeat_delay=0.4,       # seconds before a held direction repeats
    repeat_interval=0.1,
    axis_threshold=0.55,
    axis_release_threshold=0.35,
)
# Pass config when constructing the manager:
# ui = UIManager(root, navigation_enabled=True, navigation_config=config)
```

Default controls:

| Input | Behavior |
| --- | --- |
| Arrow keys / D-pad / left stick | Move focus; the stick uses a dead zone and a dominant direction. |
| Tab / Shift+Tab | Next / previous focusable component. |
| Enter / keypad Enter / Space / controller south button | Activate once on press. |
| Escape / controller east button | Cancel editing or close the top modal. Unhandled Cancel returns to the application. |

The first navigation command selects `root.default_focus` or the first eligible
control without activating it. Alternatively, call `ui.set_focus(play_button)`
when opening a menu. Focus changes ignore decorative labels, disabled/hidden
ancestors, collapsed content, and controls clipped by fixed containers.
Scrollable lists automatically reveal the focused control. Hover does not move
keyboard focus; a mouse click does.

Use `ui.draw(screen)` for the tree and focus overlay, and call `ui.update(dt)`
each frame (`dt` in seconds). Built-in controls also show focus when drawn
through `root.draw(screen)`. Keep one application-owned event loop:

```python
for event in pygame.event.get():
    if event.type == pygame.QUIT:
        running = False
    elif not ui.handle_event(event):
        handle_game_event(event)

ui.update(dt)
screen.fill((30, 30, 40))
ui.draw(screen)
pygame.display.flip()

# Pause/resume the extra navigation without rebuilding the UI:
ui.navigation_enabled = False
ui.set_navigation_enabled(True)

# Before pygame.quit(), release handles opened by the manager:
ui.close()
```

`handle_event()` returns a boolean indicating UI consumption. If gameplay polls
held keys directly, gate that polling on the game's menu/gameplay state as well.
The manager never drains the event queue or changes global keyboard repeat to
implement navigation. Focus loss, device removal, and disabling navigation clear
held navigation state. Accept and Cancel do not auto-repeat.

Set `component.focusable = False` to exclude an interactive control. Use
`component.tab_index` to change sequential order (lower values first; equal
values preserve tree order). Directional navigation first tries explicit
neighbors, then follows nested layout branches. Geometry is the fallback for
freely positioned controls:

```python
play_button.navigation_neighbors[UIAction.RIGHT] = settings_button
root.default_focus = play_button
ui.handle_action(UIAction.DOWN)  # one-shot action from another input source
```

Button, ToggleButton, Select, Radio, Slider, TextInput, CodeEditor, and
CollapsibleContainer participate automatically. Radio is one focus stop;
arrows normally move past the entire group without changing its value. Accept
enters editing, up/down previews enabled, visible options, and another Accept
commits the highlighted option and ends editing. Cancel or focus loss discards
the preview. The focus outline marks the previewed row while the radio dot
continues to show the committed value. Mouse clicks still select directly.
`Radio.highlighted_index` exposes the preview; `selected_index` and `get_value()`
expose the committed selection. Navigation and previews do not fire option
callbacks; confirmation or mouse selection does. While editing, directional
input stays in the group; outside editing, arrows navigate to neighboring
controls. This uses the same `editing`, `end_edit()` and `handle_ui_action()`
contracts as other editable controls, without widget-specific manager routing.
Slider left/right adjusts by `step`
(default `1`), while up/down leaves the slider. For a slider inside a horizontal
menu, pass `navigation_edit_mode=True`: Accept enters/leaves adjustment mode,
Cancel leaves it, and left/right outside that mode moves focus. A collapsible
section's focus rectangle covers its header.

Nested menus follow these rules:

| Context | Controls |
| --- | --- |
| Expanded vertical section | Down enters its first control, continues through its contents, then reaches the next section header. Up follows the reverse order. |
| Collapsed section | Up/down skips its contents. Accept opens it; Down then enters the first eligible control. |
| Section header | Left/right moves directly to a neighboring section/column, preserving open/closed states. Accept toggles the section; Down enters its contents if open. |
| Section contents | Left returns to the nearest enclosing header when no local horizontal control handles it. Cancel also returns to the header after closing any editor or modal. |
| Horizontal row | Left/right moves between its controls. Up/down leaves the row and preserves horizontal alignment when entering another row. |
| Multiple columns | Up/down stays in the current column, including at its boundaries. Horizontal transitions between columns enter a section header rather than an arbitrary nested control. |

With `wrap=True`, directional wrapping stays within the corresponding layout
branch; Tab/Shift+Tab still traverse the full active focus scope. Disabled and
hidden controls and decorative labels are skipped. Entering a section during its
opening animation reveals the focused control immediately. Scrollable columns
remain navigable when nested inside another clipped layout. The grouped demo in
`src/main.py` makes both columns scrollable so their lower controls are reachable.

Select focuses its current option on opening. Directions browse without changing
the value; Accept selects and Cancel dismisses. For custom dialogs, attach the
dialog to the tree, then use `ui.push_modal(dialog, initial_focus=button)` and
`ui.pop_modal(dialog)`. Popping restores the previous valid focus; the caller
controls dialog visibility/removal. Cancel calls the top modal's `close()` hook,
or hides and pops a modal without that hook. Nested scopes are supported, and
legacy `ui.modal = dialog` / `ui.modal = None` assignments still work.

Recognized gamepads use SDL controller mappings (south/east correspond to the
usual accept/back positions, independently of button labels). Other joysticks
use configurable raw buttons, hat `0`, and axes `(0, 1)`. For example:

```python
config.keyboard_bindings[pygame.K_s] = UIAction.DOWN
config.joystick_bindings = {2: UIAction.ACCEPT, 3: UIAction.CANCEL}
config.controller_bindings[pygame.CONTROLLER_BUTTON_Y] = UIAction.ACCEPT
config.joystick_axes = (0, 1)
# Optional: restrict the menu to a connected device's instance ID.
config.controller_id = joystick.get_instance_id()
```

Without `controller_id`, the first device providing a meaningful menu input owns
gamepad navigation until disconnected or navigation is reset. Device indices are
used only when opening devices; routing uses instance IDs. Controller-backed
joystick events are suppressed to avoid duplicate actions. Physical mappings can
vary for raw joysticks; adjust their bindings for the device.

### Text editing and future on-screen keyboards

With navigation enabled, focusing a text field selects it; Accept starts editing.
Clicking it with the mouse starts editing directly. While editing, keyboard
arrows, spaces and Tab belong to the editor. Enter commits a single-line input
and inserts a newline in a multiline input. Escape cancels the current session,
restoring its original text, selection and undo/redo history. Gamepad directions
stay inside the editing interaction; gamepad Accept commits it.

`TextInput.begin_edit()` returns a `TextEditSession` supporting `insert_text`,
`backspace`, `commit`, and `cancel`. `input.on_edit_requested` is an optional
callback receiving this session when Accept starts editing. It can later open
a keyboard modal; the session remains usable while that modal has focus:

```python
def request_keyboard(session):
    # Build/show your keyboard and route its character buttons through:
    session.insert_text("ş")  # same filtering and history as TextInput
    # On Done: session.commit(), then close/pop the keyboard modal.
    # On Cancel: session.cancel(), then close/pop the keyboard modal.

name_input.on_edit_requested = request_keyboard
```

This release provides the session hook, not an on-screen keyboard widget.
Legacy `KEYDOWN.unicode` typing remains the default. To use Pygame Unicode
`TEXTINPUT` events instead, construct the manager with
`NavigationConfig(text_input_events=True)` and ensure the application enables
Pygame text input. In that mode printable `KEYDOWN.unicode` is ignored to prevent
double insertion; editing shortcuts still use key events.

Custom controls can set `focusable = True`, override `activate()` and
`handle_ui_action(action)` (return `True` when consumed), and optionally override
`get_navigation_rect()`. `ui.draw()` overlays their focus rectangle even when they
implement their own drawing.

Run the mixed-control example after an editable install:

```bash
python examples/navigation_menu.py
```

## CodeEditor (syntax highlight)

`CodeEditor`, `TextInput` sinifini inherit eder ve anahtar kelimeleri renk/bold/italic ile cizer.

```python
editor = CodeEditor(
    rect=(24, 520, 620, 170),
    initial_text="for i in range(3):\n    print(i)",
    keyword_styles={
        "for": {"color": (0, 120, 255), "bold": True},
        "in": {"color": (0, 120, 255), "bold": True},
        "range": {"color": (200, 120, 30), "italic": True},
    },
)
root.add_child(editor)

# Autocomplete altyapisi (UI'siz provider hook)
def my_provider(full_text, cursor_pos, prefix):
    return ["for", "format", "from"] if prefix.startswith("f") else []

editor.set_autocomplete_provider(my_provider)
suggestions = editor.request_completions()
```

## TextInput allowed_char_mode

- `ALLOW_ALL_CHARS`
- `TEXT_ONLY`
- `NUMBER_ONLY`
- `HEX_ONLY`
- `BINARY_ONLY`
- `OCTAL_ONLY`

## Creating custom widgets

Subclass `UIComponent` and override any of the following hooks:

- `draw(surface)` for custom rendering
- `handle_event(event)` for keyboard/mouse logic
- `on_click(event)` for click behavior

## Automated tests

For development, run `python -m pip install -e . -r requirements-test.txt`, then `python -m pytest`.
Published packages include only the library; tests and test dependencies are excluded.
See [tests/README.md](tests/README.md) for headless fixtures, the UI driver,
coverage, CI, and branch protection setup. See the
[verification report](tests/REPORT.md) for the current results and fixed defects.

## License

MIT
