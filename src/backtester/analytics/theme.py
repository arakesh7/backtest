"""
Convenience alias module for tearsheet themes.
"""

from .themes import (
    BaseTheme,
    DefaultTheme,
    InstitutionalTheme,
    MinimalTheme,
    SimpleTheme,
    get_theme,
    list_themes,
    register_theme,
)

__all__ = [
    "BaseTheme",
    "DefaultTheme",
    "InstitutionalTheme",
    "SimpleTheme",
    "MinimalTheme",
    "get_theme",
    "list_themes",
    "register_theme",
]
