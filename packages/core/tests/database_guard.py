from sqlalchemy import URL, make_url


def require_test_database(raw_url: str) -> URL:
    """Refuse any database that is not clearly a test one, because tests erase data."""
    url = make_url(raw_url)
    if not (url.database or "").endswith("_test"):
        raise RuntimeError(f"Tests need a database named *_test, not {url.database!r}.")
    return url
