"""Opt-in order audit: pytest -p tests.helpers.order --test-order=reverse."""

import random

import pytest


def pytest_addoption(parser):
    group = parser.getgroup("order audit")
    group.addoption("--test-order", choices=("reverse", "shuffle"), default="reverse")
    group.addoption("--test-seed", type=int, default=20261127)


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    if config.getoption("--test-order") == "reverse":
        items.reverse()
    else:
        random.Random(config.getoption("--test-seed")).shuffle(items)
