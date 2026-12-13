"""Downloads from the web without blocking the overlay, with a cache on disk."""

from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkDiskCache,
    QNetworkReply,
    QNetworkRequest,
)

USER_AGENT = f"poetk-economy/{version('poetk-economy')} (bepz@bepz.dev)"
"""Tells poe.ninja which program asks."""

TIMEOUT_MS = 20_000


class Downloader:
    """Gets files over HTTP, and keeps them as long as the server allows.

    Each download calls back on Qt's event loop when it ends, so the overlay
    keeps running meanwhile.
    """

    def __init__(self, cache_dir: Path) -> None:
        """Keep downloaded files in ``cache_dir``."""
        self._manager = QNetworkAccessManager()
        self._manager.setTransferTimeout(TIMEOUT_MS)
        cache = QNetworkDiskCache(self._manager)
        cache.setCacheDirectory(str(cache_dir))
        self._manager.setCache(cache)
        self._replies: set[QNetworkReply] = set()

    def get(
        self,
        url: str,
        on_done: Callable[[bytes], None],
        on_error: Callable[[str], None],
        *,
        prefer_cache: bool = False,
    ) -> None:
        """Download ``url``, then call ``on_done`` with it, or ``on_error``.

        Args:
            url: What to download.
            on_done: Gets the downloaded data.
            on_error: Gets what went wrong, to show the user.
            prefer_cache: Use a copy in the cache even if it's out of date,
                for files that don't change, like pictures.
        """
        request = QNetworkRequest(QUrl(url))
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, USER_AGENT)
        if prefer_cache:
            request.setAttribute(
                QNetworkRequest.Attribute.CacheLoadControlAttribute,
                QNetworkRequest.CacheLoadControl.PreferCache,
            )
        reply = self._manager.get(request)
        self._replies.add(reply)
        reply.finished.connect(lambda: self._finish(reply, on_done, on_error))

    def close(self) -> None:
        """Cancel the downloads that haven't ended, without calling back.

        The downloader can't download anything after.
        """
        for reply in self._replies:
            reply.finished.disconnect()
            reply.abort()
        self._replies.clear()
        # Python would delete the manager whenever it collects garbage, which
        # can crash Qt while it still winds the cancelled downloads up. Qt
        # deletes it, and its downloads with it, once it's done with them.
        self._manager.deleteLater()

    def _finish(
        self,
        reply: QNetworkReply,
        on_done: Callable[[bytes], None],
        on_error: Callable[[str], None],
    ) -> None:
        self._replies.discard(reply)
        reply.deleteLater()
        if reply.error() is QNetworkReply.NetworkError.NoError:
            on_done(bytes(reply.readAll().data()))
        else:
            on_error(reply.errorString())
