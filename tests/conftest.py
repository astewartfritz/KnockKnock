import tempfile

import pytest
from fastapi.testclient import TestClient

from knock_knock.api.server import create_app


@pytest.fixture
def client():
    """A TestClient backed by a throwaway on-disk SQLite database."""
    with tempfile.TemporaryDirectory() as data_dir:
        app = create_app(data_dir=data_dir)
        with TestClient(app) as c:
            yield c
