import pytest

from helpers import client


@pytest.fixture(autouse=True)
def clean_state():
    client.post("/reset")