import pytest
from database_guard import require_test_database


@pytest.mark.parametrize("name", ["jimi", "jimi_test2", "test", "", "jimi_TEST"])
def test_refuses_other_databases(name: str) -> None:
    with pytest.raises(RuntimeError) as caught:
        require_test_database(f"postgresql+asyncpg://jimi:hunter2@127.0.0.1/{name}")
    assert "hunter2" not in str(caught.value)


def test_accepts_test_database() -> None:
    url = require_test_database("postgresql+asyncpg://jimi:x@127.0.0.1/jimi_test")
    assert url.database == "jimi_test"
