import os

import pygame
import pytest

from pygame_widget_kit import Slider
from tests.helpers.components import EventProbe

pytestmark = pytest.mark.infrastructure


def test_dummy_drivers_are_used_before_initialization(surface):
    assert os.environ["SDL_AUDIODRIVER"] == "dummy"
    assert pygame.display.get_driver() == "dummy"
    assert surface.get_size() == (800, 600)
    assert pygame.mixer.get_init() is not None


def test_fresh_manager_and_queue_have_no_state(driver):
    assert driver.manager.focused is None
    assert driver.manager.active is None
    assert driver.manager.modal is None
    assert driver.manager.root.children == []
    assert pygame.event.get() == []
    assert pygame.key.get_repeat() == (0, 0)
    assert pygame.mouse.get_pos() == (0, 0)
    assert not any(pygame.mouse.get_pressed())
    assert pygame.key.get_mods() == pygame.KMOD_NONE


def test_mouse_events_and_global_state_stay_consistent(root, driver):
    probe = EventProbe((20, 20, 100, 40))
    root.add_child(probe)

    driver.mouse_down((30, 30))

    assert pygame.mouse.get_pos() == (30, 30)
    assert pygame.mouse.get_pressed() == (True, False, False)
    assert probe.events[-1].type == pygame.MOUSEBUTTONDOWN
    driver.move_mouse((70, 30))
    assert probe.events[-1].buttons == (True, False, False)
    driver.mouse_up((70, 30))
    assert not any(pygame.mouse.get_pressed(5))
    assert driver.manager.active is None


@pytest.mark.parametrize("key,mask", [
    (pygame.K_LCTRL, pygame.KMOD_LCTRL), (pygame.K_LSHIFT, pygame.KMOD_LSHIFT),
    (pygame.K_LALT, pygame.KMOD_LALT), (pygame.K_LMETA, pygame.KMOD_LMETA),
])
def test_modifier_keys_and_event_fields_match_global_state(root, driver, key, mask):
    probe = EventProbe((20, 20, 100, 40))
    root.add_child(probe)
    driver.click_widget(probe)

    driver.key_down(key)
    driver.key_down(pygame.K_a, "a")

    assert pygame.key.get_mods() == mask
    assert probe.events[-1].mod == mask
    driver.key_up(key)
    assert pygame.key.get_mods() == pygame.KMOD_NONE


def test_frame_advances_both_clocks_without_waiting(driver):
    driver.frame(0.125)
    driver.frame(0.375)

    assert driver.clock.time() == 1000.5
    assert pygame.time.get_ticks() == 500


def test_posted_events_can_be_dispatched_from_the_queue(root, driver):
    probe = EventProbe((20, 20, 100, 40))
    root.add_child(probe)
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(30, 30), button=1))

    driver.pump_events()

    assert probe.events[-1].type == pygame.MOUSEBUTTONDOWN
    assert pygame.mouse.get_pressed()[0]
    assert pygame.event.get() == []


def test_slider_draw_reads_controlled_mouse_position(root, driver):
    slider = Slider(pos=(20, 20), size=(200, 20))
    root.add_child(slider)

    driver.mouse_down((30, 30))
    driver.frame(0)
    driver.move_mouse((120, 30))
    driver.frame(0.016)

    assert slider.get_value() == pytest.approx(50)
    driver.mouse_up((120, 30))
    driver.frame(0)
    assert not slider.dragging


@pytest.mark.parametrize("iteration", [0, 1])
def test_resources_are_fresh_even_when_a_previous_test_left_state(root, driver, clipboard, iteration):
    assert pygame.mouse.get_pos() == (0, 0)
    assert pygame.key.get_mods() == 0
    assert pygame.event.get() == []
    assert pygame.scrap.get(pygame.SCRAP_TEXT) is None
    assert root.children == [] and driver.manager.animation_manager.animations == []
    probe = EventProbe((20, 20, 100, 40))
    root.add_child(probe)

    driver.mouse_down((30, 30))
    driver.key_down(pygame.K_LSHIFT)
    driver.manager.modal = probe
    pygame.scrap.put(pygame.SCRAP_TEXT, b"leftover")
    pygame.event.post(pygame.event.Event(pygame.USEREVENT, iteration=iteration))
    driver.manager.animation_manager.animate_attr(probe, "z_index", 10, duration=1)

    assert driver.manager.active is probe and driver.manager.focused is probe


def test_key_up_driver_event_and_global_modifiers_are_consistent(driver):
    driver.key_down(pygame.K_LCTRL)

    event = driver.key_up(pygame.K_LCTRL)

    assert event.type == pygame.KEYUP and event.key == pygame.K_LCTRL
    assert event.mod == pygame.key.get_mods() == 0


def test_modifier_context_restores_state_even_after_an_exception(driver):
    with pytest.raises(RuntimeError):
        with driver.modifiers(pygame.KMOD_ALT | pygame.KMOD_META):
            assert pygame.key.get_mods() == pygame.KMOD_ALT | pygame.KMOD_META
            raise RuntimeError("leave modifiers")

    assert pygame.key.get_mods() == 0
