"""Regression for the pinned Playwright callback dispatch contract (no browser needed)."""
from __future__ import annotations

import inspect
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from browser_navigation import delayed_route_handler
from playwright.async_api._generated import mapping


class DelayedRouteHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_pinned_dispatch_does_not_replace_recording_list(self):
        first, second = [], []
        handler_a = delayed_route_handler(first, delay_seconds=0)
        handler_b = delayed_route_handler(second, delay_seconds=0)
        self.assertEqual(len(inspect.signature(handler_a).parameters), 1)
        for handler, url in (
            (handler_a, "http://127.0.0.1:9000/quantai/app/source-preflight/one.txt?cache=1"),
            (handler_b, "http://127.0.0.1:9000/source-preflight/two.txt"),
            (handler_a, "http://127.0.0.1:9000/quantai/app/source-preflight/three.txt"),
        ):
            request = SimpleNamespace(url=url)
            route = SimpleNamespace(request=request, continue_=AsyncMock())
            # Exercise the pinned client argument mapper that forwards both Route
            # and Request from its internal dispatcher. The callback must accept
            # only Route; the separate Request must never replace its closure.
            await mapping.wrap_handler(handler)(route, request)
            route.continue_.assert_awaited_once_with()
        self.assertEqual(first, ["/quantai/app/source-preflight/one.txt", "/quantai/app/source-preflight/three.txt"])
        self.assertEqual(second, ["/source-preflight/two.txt"])


if __name__ == "__main__":
    unittest.main()
