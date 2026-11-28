"""Internationalization (i18n) loader and translator."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

SUPPORTED_LANGS = ("vi", "en")
DEFAULT_LANG = "vi"


class I18n:
    """Loads JSON locale files and resolves nested translation keys."""

    def __init__(self, locales_dir: Path, default_lang: str = DEFAULT_LANG) -> None:
        self.locales_dir = locales_dir
        self.default_lang = default_lang if default_lang in SUPPORTED_LANGS else DEFAULT_LANG
        self._translations: dict[str, dict[str, Any]] = {}
        self._load_all()

    def _load_all(self) -> None:
        for lang in SUPPORTED_LANGS:
            path = self.locales_dir / f"{lang}.json"
            if not path.exists():
                logger.warning("Locale file missing: %s", path)
                self._translations[lang] = {}
                continue
            with path.open("r", encoding="utf-8") as fh:
                self._translations[lang] = json.load(fh)
        logger.info("Loaded locales: %s", list(self._translations.keys()))

    def t(self, key: str, lang: str | None = None, **kwargs: Any) -> str:
        """Translate a dotted key (e.g. 'onboarding.welcome') with optional format args."""
        resolved_lang = lang if lang in self._translations else self.default_lang
        value = self._lookup(self._translations.get(resolved_lang, {}), key)
        if value is None and resolved_lang != self.default_lang:
            value = self._lookup(self._translations.get(self.default_lang, {}), key)
        if value is None:
            logger.warning("Missing translation key '%s' for lang '%s'", key, resolved_lang)
            return key

        text = str(value)
        if kwargs:
            try:
                return text.format(**kwargs)
            except KeyError as exc:
                logger.warning("Format error for key '%s': %s", key, exc)
                return text
        return text

    @staticmethod
    def _lookup(data: dict[str, Any], dotted_key: str) -> Any:
        current: Any = data
        for part in dotted_key.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return None
        return current
