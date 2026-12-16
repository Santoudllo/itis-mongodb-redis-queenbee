import os
import sys

os.environ["USE_MONGOMOCK"] = "1"          # base simulée : aucun Docker requis
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest  # noqa: E402

from db import get_db  # noqa: E402
from seed_users import seed  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def comptes():
    seed(get_db())
