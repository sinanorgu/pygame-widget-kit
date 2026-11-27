"""Headless setup runs before importing pygame or any framework module."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import importlib
from types import SimpleNamespace
from unittest.mock import Mock

import pygame
import pytest

from pygame_widget_kit import UIManager, Widget
from tests.helpers.driver import FakeClock, InputState, UIDriver


@pytest.fixture(autouse=True)
def pygame_environment():
    # Each test owns all SDL modules, including repeat and event queue state.
    pygame.quit()
    pygame.init()
    pygame.display.set_mode((800, 600))
    pygame.key.set_repeat()
    pygame.event.clear()
    try:
        yield
    finally:
        pygame.event.clear()
        pygame.key.set_repeat()
        pygame.quit()


@pytest.fixture
def surface(pygame_environment):
    return pygame.display.get_surface()


@pytest.fixture(autouse=True)
def clock(monkeypatch, pygame_environment):
    clock = FakeClock()
    text_input_module = importlib.import_module("pygame_widget_kit.TextInput")
    # Replace the module reference, leaving the process-wide time module intact.
    monkeypatch.setattr(text_input_module, "time", clock)
    monkeypatch.setattr(pygame.time, "get_ticks", clock.get_ticks)
    return clock


@pytest.fixture(autouse=True)
def input_state(monkeypatch, pygame_environment):
    state = InputState()
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: state.pos)
    monkeypatch.setattr(pygame.mouse, "get_pressed", state.get_pressed)
    monkeypatch.setattr(pygame.key, "get_mods", lambda: state.mods)
    return state


@pytest.fixture(autouse=True)
def clipboard(monkeypatch, pygame_environment):
    """Replace only OS/SDL boundaries, preserving copy/cut/paste widget logic."""
    text_input_module = importlib.import_module("pygame_widget_kit.TextInput")
    memory = {}
    clipboard = Mock()
    clipboard.put.side_effect = lambda kind, data: memory.__setitem__(kind, data)
    clipboard.get.side_effect = lambda kind: memory.get(kind)
    monkeypatch.setattr(pygame.scrap, "get_init", lambda: True)
    monkeypatch.setattr(pygame.scrap, "init", Mock())
    monkeypatch.setattr(pygame.scrap, "put", clipboard.put)
    monkeypatch.setattr(pygame.scrap, "get", clipboard.get)

    def forbidden_process(*args, **kwargs):
        raise AssertionError("Tests must never access the operating system clipboard")

    # Blocking subprocess calls also catches accidental unmocked clipboard paths.
    monkeypatch.setattr(text_input_module, "subprocess", SimpleNamespace(
        Popen=forbidden_process, run=forbidden_process, PIPE=-1,
    ))
    monkeypatch.setattr(text_input_module.TextInput, "_set_os_clipboard_text", lambda self, text: False)
    monkeypatch.setattr(text_input_module.TextInput, "_get_os_clipboard_text", lambda self: None)
    return clipboard


@pytest.fixture
def root(surface):
    return Widget((0, 0, *surface.get_size()), border_color=None)


@pytest.fixture
def manager(root):
    return UIManager(root)


@pytest.fixture
def driver(manager, surface, input_state, clock):
    return UIDriver(manager, surface, input_state, clock)


def pytest_collection_modifyitems(items):
    for item in items:
        for category in ("unit", "interaction", "integration", "regression"):
            if category in item.path.parts:
                item.add_marker(getattr(pytest.mark, category))
