"""Tests for per-config timeout handling in configuration loading."""

import json
import os

import pytest

from simple_jira_mcp.config import load_configs


class TestLoadConfigsTimeout:
    @staticmethod
    def _set_env(timeout=None, config_id="test"):
        """Write a one-entry config to the env, optionally with a timeout."""
        item = {
            "id": config_id,
            "url": "https://test.atlassian.net",
            "email": "test@example.com",
            "token": "test-token",
        }
        if timeout is not None:
            item["timeout"] = timeout
        os.environ["JIRA_CONFIG_JSON"] = json.dumps([item])

    @pytest.mark.parametrize(
        "timeout,expected",
        [(None, 30.0), (90.5, 90.5), (5, 5.0)],
        ids=["omitted", "float", "int"],
    )
    def test_loads_timeout_as_float(self, clean_config, timeout, expected):
        self._set_env(timeout=timeout)

        loaded = load_configs()[0].timeout

        assert isinstance(loaded, float)
        assert loaded == expected

    def test_is_per_config(self, clean_config):
        config_data = [
            {
                "id": "fast",
                "url": "https://fast.atlassian.net",
                "email": "a@example.com",
                "token": "a",
                "timeout": 5,
            },
            {
                "id": "slow",
                "url": "https://slow.atlassian.net",
                "email": "b@example.com",
                "token": "b",
            },
        ]
        os.environ["JIRA_CONFIG_JSON"] = json.dumps(config_data)

        configs = load_configs()

        assert configs[0].timeout == 5.0
        assert configs[1].timeout == 30.0

    @pytest.mark.parametrize(
        "item,reason",
        [
            ({"timeout": "30"}, "must be a number"),
            ({"timeout": True}, "must be a number"),
            # Reject an explicit `"timeout": null` value.
            ({"timeout": None}, "must be a number"),
            ({"timeout": 0}, "must be positive"),
            ({"timeout": -1}, "must be positive"),
            ({"timeout": float("nan")}, "must be finite"),
            ({"timeout": float("inf")}, "must be finite"),
            ({"timeout": float("-inf")}, "must be finite"),
            ({"timeout": 10**400}, "must be finite"),
        ],
        ids=[
            "string",
            "bool",
            "null",
            "zero",
            "negative",
            "nan",
            "inf",
            "negative-inf",
            "overflows-float",
        ],
    )
    def test_rejects_invalid_timeout(self, clean_config, item, reason):
        os.environ["JIRA_CONFIG_JSON"] = json.dumps(
            [
                {
                    "id": "test",
                    "url": "https://test.atlassian.net",
                    "email": "test@example.com",
                    "token": "test-token",
                    **item,
                }
            ]
        )

        with pytest.raises(
            ValueError, match=f"^Config 'test' has invalid 'timeout': {reason}"
        ):
            load_configs()

    @pytest.mark.parametrize("config_id", ["work", "  work  "], ids=["plain", "padded"])
    def test_error_names_the_trimmed_config_id(self, clean_config, config_id):
        self._set_env(timeout=-1, config_id=config_id)

        with pytest.raises(ValueError, match="Config 'work' has invalid 'timeout'"):
            load_configs()
