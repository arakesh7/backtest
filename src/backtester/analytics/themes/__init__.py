"""
Tearsheet Theme System.

Allows users to easily choose or create themes when generating performance tearsheets.
Available built-in themes:
- 'default' / 'institutional' / 'modern': Full institutional analytics dashboard with split SVG charts,
  interactive HUD crosshairs, 8-pack ratio tiles, monthly heatmap, and interactive trade ledger.
- 'simple' / 'minimal': Clean, compact executive performance summary with minimal footprint.
"""

from typing import Any, Dict, List, Optional, Type, Union

from .base import BaseTheme
from .default import DefaultTheme, InstitutionalTheme
from .simple import MinimalTheme, SimpleTheme

_THEME_REGISTRY: Dict[str, Type[BaseTheme]] = {
    "default": DefaultTheme,
    "institutional": InstitutionalTheme,
    "modern": DefaultTheme,
    "simple": SimpleTheme,
    "minimal": MinimalTheme,
}


def register_theme(
    name: str,
    theme_cls: Type[BaseTheme],
    override: bool = False,
) -> None:
    """
    Registers a custom theme class.

    Args:
        name: Unique theme identifier (case-insensitive).
        theme_cls: Subclass of BaseTheme.
        override: Whether to overwrite an existing theme with the same name.
    """
    key = name.strip().lower()
    if not (isinstance(theme_cls, type) and issubclass(theme_cls, BaseTheme)):
        raise TypeError(f"Theme class {theme_cls} must be a subclass of BaseTheme")
    if key in _THEME_REGISTRY and not override:
        raise ValueError(f"Theme '{key}' is already registered. Set override=True to replace.")
    _THEME_REGISTRY[key] = theme_cls


def get_theme(theme: Union[str, BaseTheme, Type[BaseTheme], None] = None) -> BaseTheme:
    """
    Resolves a theme specification into a BaseTheme instance.

    Args:
        theme: Theme name string ('default', 'simple', etc.), BaseTheme instance,
               or BaseTheme subclass. Defaults to 'default' if None.

    Returns:
        An instance of BaseTheme.
    """
    if theme is None:
        return _THEME_REGISTRY["default"]()
    if isinstance(theme, BaseTheme):
        return theme
    if isinstance(theme, type) and issubclass(theme, BaseTheme):
        return theme()
    if isinstance(theme, str):
        key = theme.strip().lower()
        if key not in _THEME_REGISTRY:
            available = ", ".join(f"'{k}'" for k in sorted(_THEME_REGISTRY.keys()))
            raise ValueError(f"Unknown theme '{theme}'. Available themes: {available}")
        return _THEME_REGISTRY[key]()
    raise TypeError(
        f"Invalid theme type: {type(theme).__name__}. Expected str, BaseTheme instance, or BaseTheme subclass."
    )


def list_themes() -> List[str]:
    """Returns a list of all registered theme names."""
    return sorted(list(_THEME_REGISTRY.keys()))


__all__ = [
    "BaseTheme",
    "DefaultTheme",
    "InstitutionalTheme",
    "SimpleTheme",
    "MinimalTheme",
    "register_theme",
    "get_theme",
    "list_themes",
]
