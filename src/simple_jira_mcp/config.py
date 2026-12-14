"""Configuration loading for Jira MCP Server."""

import json
import logging
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)


DEFAULT_TIMEOUT = 30.0
_UNSAFE_URL_CHAR = re.compile(r"[\x00-\x1f\x7f]|\s")


REQUIRED_FIELDS = ("id", "url", "email", "token")


@dataclass(frozen=True)
class JiraConfig:
    """Configuration for a single Jira instance."""

    id: str
    url: str
    email: str
    token: str = field(repr=False)
    timeout: float = DEFAULT_TIMEOUT


@dataclass
class _ConfigState:
    """The configurations loaded by load_configs and the default's ID."""

    configs: list[JiraConfig] = field(default_factory=list)
    default_config_id: str | None = None


_state = _ConfigState()


def _parse_timeout(item: dict[str, Any], config_id: str) -> float:
    """Read the optional per-config 'timeout' field.

    Args:
        item: A single raw config object from JIRA_CONFIG_JSON.
        config_id: The validated config ID, used in error messages.

    Returns:
        The timeout in seconds, or DEFAULT_TIMEOUT when the field is absent.

    Raises:
        ValueError: If the value is not a positive number.
    """
    if "timeout" not in item:
        return DEFAULT_TIMEOUT

    value = item["timeout"]
    # bool is a subclass of int, so `true` would otherwise become 1.0.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"Config '{config_id}' has invalid 'timeout': must be a number"
        raise ValueError(msg)

    if not -sys.float_info.max <= value <= sys.float_info.max:
        msg = f"Config '{config_id}' has invalid 'timeout': must be finite"
        raise ValueError(msg)

    if value <= 0:
        msg = f"Config '{config_id}' has invalid 'timeout': must be positive"
        raise ValueError(msg)

    return float(value)


def _validate_url(url: str, config_id: str) -> str:
    """Validate a Jira base URL and strip trailing slashes."""
    # Basic auth over plain http would send the API token in cleartext.
    if not url.lower().startswith("https://"):
        msg = f"Config '{config_id}' has invalid 'url': must start with https://"
        raise ValueError(msg)
    if _UNSAFE_URL_CHAR.search(url):
        msg = (
            f"Config '{config_id}' has invalid 'url': "
            "must not include whitespace or control characters"
        )
        raise ValueError(msg)
    try:
        parts = urlsplit(url)
        host = parts.hostname
        # Reading the port validates it: urlsplit parses it lazily.
        port = parts.port
    except ValueError:
        msg = f"Config '{config_id}' has invalid 'url': malformed host or port"
        raise ValueError(msg) from None
    if port == 0:
        msg = f"Config '{config_id}' has invalid 'url': malformed host or port"
        raise ValueError(msg)
    if parts.username is not None or parts.password is not None:
        msg = (
            f"Config '{config_id}' has invalid 'url': "
            "must not include embedded credentials"
        )
        raise ValueError(msg)
    if not host:
        msg = f"Config '{config_id}' has invalid 'url': must include a host"
        raise ValueError(msg)
    # API paths are appended to the URL, so a query or fragment would
    # swallow them.
    if "?" in url or "#" in url:
        msg = (
            f"Config '{config_id}' has invalid 'url': "
            "must not include a query string or fragment"
        )
        raise ValueError(msg)
    return url.rstrip("/")


def _parse_config(item: object) -> JiraConfig:
    """Validate one raw config object from JIRA_CONFIG_JSON.

    Args:
        item: A single decoded element of the JIRA_CONFIG_JSON array.

    Returns:
        The validated configuration.

    Raises:
        ValueError: If the item is not an object, a required field is missing,
            not a string or empty, the URL is invalid, or the timeout is
            invalid.
    """
    if not isinstance(item, dict):
        msg = "Each config must be an object"
        raise ValueError(msg)

    values: dict[str, str] = {}
    for name in REQUIRED_FIELDS:
        if name not in item:
            msg = f"Missing required field '{name}' in config"
            raise ValueError(msg)
        if not isinstance(item[name], str):
            msg = f"Field '{name}' in config must be a string"
            raise ValueError(msg)
        values[name] = item[name].strip()
        if not values[name]:
            msg = f"Field '{name}' in config must not be empty"
            raise ValueError(msg)

    return JiraConfig(
        id=values["id"],
        url=_validate_url(values["url"], values["id"]),
        email=values["email"],
        token=values["token"],
        timeout=_parse_timeout(item, values["id"]),
    )


def load_configs() -> list[JiraConfig]:
    """Load Jira configurations from JIRA_CONFIG_JSON.

    Returns:
        List of JiraConfig instances.

    Raises:
        ValueError: If JIRA_CONFIG_JSON is not set or invalid, or two configs
            share an id.
    """
    config_json = os.environ.get("JIRA_CONFIG_JSON")
    if not config_json:
        msg = "JIRA_CONFIG_JSON environment variable not set"
        raise ValueError(msg)

    try:
        configs_data = json.loads(config_json)
    except json.JSONDecodeError as e:
        msg = f"Invalid JSON in JIRA_CONFIG_JSON: {e}"
        raise ValueError(msg) from e

    if not isinstance(configs_data, list) or not configs_data:
        msg = "JIRA_CONFIG_JSON must be a non-empty array"
        raise ValueError(msg)

    configs: list[JiraConfig] = []
    for item in configs_data:
        config = _parse_config(item)
        if any(existing.id == config.id for existing in configs):
            msg = f"Duplicate config id '{config.id}'"
            raise ValueError(msg)
        configs.append(config)

    _state.configs = configs
    _state.default_config_id = configs[0].id
    logger.info("Loaded %d Jira configuration(s)", len(configs))
    return configs


def get_configs() -> list[JiraConfig]:
    """Get all loaded configurations.

    Returns:
        List of JiraConfig instances.
    """
    return _state.configs


def get_config(config_id: str | None = None) -> JiraConfig | None:
    """Get a specific configuration by ID.

    Args:
        config_id: The configuration ID. If None, returns the default config.

    Returns:
        JiraConfig if found, None otherwise.
    """
    target_id = _state.default_config_id if config_id is None else config_id
    if not target_id:
        return None

    for config in _state.configs:
        if config.id == target_id:
            return config
    return None


def get_default_config_id() -> str | None:
    """Get the default configuration ID.

    Returns:
        The default config ID, or None if no configs loaded.
    """
    return _state.default_config_id


def reset_config_state() -> None:
    """Clear cached configuration state for tests."""
    _state.configs = []
    _state.default_config_id = None
