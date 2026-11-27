import pygame
import pytest

from pygame_widget_kit import LoadingSpinner, ProgressBar


def test_progress_value_animation_reaches_target_and_can_be_retargeted(root, driver):
    progress = ProgressBar((20, 20, 300, 40))
    root.add_child(progress)

    progress.set_value(100)
    assert progress.get_value() == 100 and progress.display_value == 0
    driver.frame(0.1)
    assert 0 < progress.display_value < 100
    progress.set_value(50)
    driver.frame(1)

    assert progress.display_value == 50 and progress.get_progress_ratio() == 0.5


def test_progress_activity_loops_and_deactivation_stops_it(root, driver):
    progress = ProgressBar((20, 20, 300, 40), value=50, activity_animation_enabled=True)
    root.add_child(progress)

    progress.activate()
    driver.frame(0.2)
    assert 0 < progress.shimmer_phase < 1
    driver.frame(1)
    driver.frame(0.2)
    assert 0 < progress.shimmer_phase < 1
    progress.deactivate()
    driver.frame(1)

    assert not progress.activity_active and progress.shimmer_phase == 0


@pytest.mark.parametrize("bar_type", sorted(ProgressBar.SUPPORTED_BAR_TYPES))
@pytest.mark.parametrize("value", [0, 50, 100])
def test_progress_render_modes_preserve_value_ratio_and_external_clip(root, driver, bar_type, value):
    progress = ProgressBar((20, 20, 300, 40), value=value, bar_type=bar_type)
    root.add_child(progress)
    driver.surface.set_clip((10, 10, 400, 200))
    previous_clip = driver.surface.get_clip()

    driver.frame(0)

    assert progress.get_value() == value and progress.get_progress_ratio() == value / 100
    assert driver.surface.get_clip() == previous_clip


def test_spinner_auto_start_rotation_stop_and_restart_use_delta_time(root, driver):
    spinner = LoadingSpinner((20, 20, 300, 60), speed_deg_per_sec=180)
    root.add_child(spinner)

    driver.frame(0.5)
    assert spinner.angle == pytest.approx(90)
    driver.frame(1.5)
    driver.frame(0.5)
    assert spinner.angle == pytest.approx(90)
    spinner.stop()
    driver.frame(1)
    assert spinner.angle == pytest.approx(90)
    spinner.start()
    driver.frame(0.5)

    assert spinner.running and spinner.angle == pytest.approx(180)


@pytest.mark.parametrize("icon_type", sorted(LoadingSpinner.SUPPORTED_ICON_TYPES))
def test_loading_icon_modes_render_without_changing_animation_state_or_clip(root, driver, icon_type):
    spinner = LoadingSpinner((20, 20, 300, 80), icon_type=icon_type, auto_start=False)
    root.add_child(spinner)
    spinner.set_text("Working")
    driver.surface.set_clip(pygame.Rect(10, 10, 400, 200))
    before = driver.surface.get_clip()

    driver.frame(0.1)

    assert spinner.text.text_str == "Working" and not spinner.running and spinner.angle == 0
    assert spinner.get_layout_height() >= spinner.rect[3]
    assert driver.surface.get_clip() == before


def test_spinner_invalid_icon_falls_back_to_default():
    spinner = LoadingSpinner((20, 20, 300, 60), auto_start=False)

    spinner.set_icon_type("invalid")

    assert spinner.icon_type == LoadingSpinner.CIRCULAR_SPOKES
