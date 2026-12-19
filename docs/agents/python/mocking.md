# Mocking with unittest.mock

Use the standard library's [unittest.mock](https://docs.python.org/3/library/unittest.mock.html)
when a test requires mocking external resources. [patch](https://docs.python.org/3/library/unittest.mock.html#patch)
as a context manager undoes itself when the block ends,
and pytest's `monkeypatch` fixture does the same for simple attribute and environment changes.

The client in `api_client.py` calls an external API, which the test must not hit:

```python
# api_client.py
import requests


class APIClient:
    def get_data(self, url: str):
        response = requests.get(url)
        return response.json()
```

Patch the request call so the test runs without network access:

```python
# tests/test_api_client.py
from unittest.mock import patch

from api_client import APIClient


class TestGetData:
    "Tests for the APIClient.get_data method."

    def test_returns_json_object(self):
        """The result of a successful get_data call is a JSON object."""
        # Arrange: patch 'requests.get' to return a mock response
        with patch("requests.get") as mock_get:
            mock_get.return_value.json.return_value = {"key": "value"}

            # Act
            result = APIClient().get_data("http://example.com/api")

        # Assert
        assert result == {"key": "value"}
        mock_get.assert_called_once_with("http://example.com/api")
```
