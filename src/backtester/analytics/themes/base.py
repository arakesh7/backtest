"""Base class for Tearsheet themes."""

from abc import ABC, abstractmethod
from typing import Any, Optional


class BaseTheme(ABC):
    """
    Abstract base class for Tearsheet themes.

    Subclasses must implement `render(self, tearsheet: Any, **kwargs: Any) -> str`.
    """

    name: str = "base"
    description: str = ""

    @abstractmethod
    def render(self, tearsheet: Any, **kwargs: Any) -> str:
        """
        Renders the tearsheet into an HTML string.

        Args:
            tearsheet: The Tearsheet instance containing computed metrics,
                       trades, equity series, and metadata.
            **kwargs: Optional theme-specific arguments.

        Returns:
            Complete, self-contained HTML document string.
        """
        raise NotImplementedError
