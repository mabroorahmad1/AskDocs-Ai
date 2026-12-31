from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_SENSITIVE_JSON_KEYS = (
    "password",
    "secret",
    "token",
    "access_token",
    "refresh_token",
    "jwt",
    "auth",
    "authorization",
    "cookie",
    "api_key",
    "private_key",
    "ssn",
    "credit_card",
)

_BLOCKED_RESOURCE_TYPES = {"image", "media", "font", "stylesheet", "other"}


@dataclass(frozen=True)
class RenderResult:
    title: str
    markdown: str
    api_markdown: str
    success: bool
    error: str | None = None
    captured_endpoints: list[str] = field(default_factory=list)


def _scrub_sensitive_data(node: Any) -> Any:
    if isinstance(node, dict):
        cleaned: dict[str, Any] = {}
        for k, v in node.items():
            if any(s in str(k).lower() for s in _SENSITIVE_JSON_KEYS):
                continue
            cleaned[k] = _scrub_sensitive_data(v)
        return cleaned
    if isinstance(node, list):
        return [_scrub_sensitive_data(item) for item in node]
    return node


def _json_payload_to_markdown(endpoint_url: str, data: Any) -> str:
    cleaned = _scrub_sensitive_data(data)
    if not cleaned:
        return ""

    parsed = urlparse(endpoint_url)
    endpoint_path = parsed.path or endpoint_url
    lines: list[str] = [f"### Data from {endpoint_path}"]

    if isinstance(cleaned, list) and cleaned and all(isinstance(x, dict) for x in cleaned[:10]):
        sample_keys = [k for k in list(cleaned[0].keys())[:6] if not str(k).startswith("_")]
        if sample_keys:
            header = "| " + " | ".join(sample_keys) + " |"
            sep = "| " + " | ".join("---" for _ in sample_keys) + " |"
            lines.extend([header, sep])
            for item in cleaned[:30]:
                row = [
                    str(item.get(k, "")).replace("|", "\\|").replace("\n", " ").strip()
                    for k in sample_keys
                ]
                lines.append("| " + " | ".join(row) + " |")
            return "\n".join(lines)

    if isinstance(cleaned, dict):
        for k, v in list(cleaned.items())[:20]:
            if isinstance(v, (str, int, float, bool)):
                lines.append(f"- **{k}**: {v}")
            elif isinstance(v, list) and v and isinstance(v[0], (str, int, float, bool)):
                vals = ", ".join(str(x) for x in v[:10])
                lines.append(f"- **{k}**: {vals}")

    return "\n".join(lines) if len(lines) > 1 else ""


class PlaywrightRenderer:
    """
    Dedicated, isolated browser rendering engine.
    Maintains a single Chromium browser process with a strict 1-job concurrency lock.
    """

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._playwright_instance: Any = None
        self._browser: Any = None
        self._init_failed = False

    def is_available(self) -> bool:
        settings = get_settings()
        if not settings.playwright_enabled or self._init_failed:
            return False
        try:
            import playwright  # noqa: F401

            return True
        except ImportError:
            return False

    async def _ensure_browser(self) -> Any:
        if self._browser is not None:
            return self._browser

        try:
            from playwright.async_api import async_playwright

            self._playwright_instance = await async_playwright().start()
            self._browser = await self._playwright_instance.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-extensions",
                    "--disable-background-networking",
                    "--js-flags=--max-old-space-size=256",
                ],
            )
            return self._browser
        except Exception as e:
            logger.warning("Failed to start Playwright browser instance: %s", e)
            self._init_failed = True
            await self.shutdown()
            return None

    async def render_and_extract(self, url: str) -> RenderResult | None:
        if not self.is_available():
            return None

        # Enforce exactly one active rendering job at a time
        async with self._lock:
            browser = await self._ensure_browser()
            if not browser:
                return None

            settings = get_settings()
            timeout_ms = settings.playwright_timeout_ms
            max_scrolls = settings.playwright_max_scrolls

            target_origin = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
            captured_json_parts: list[str] = []
            captured_urls: list[str] = []

            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1280, "height": 800},
                ignore_https_errors=False,
            )

            try:
                page = await context.new_page()

                # Block expensive resources to preserve memory and speed up rendering
                async def _route_filter(route: Any) -> None:
                    req = route.request
                    if req.resource_type in _BLOCKED_RESOURCE_TYPES:
                        await route.abort()
                    else:
                        await route.continue_()

                await page.route("**/*", _route_filter)

                # Capture useful same-origin JSON API responses
                async def _on_response(response: Any) -> None:
                    try:
                        resp_url = response.url
                        ct = response.headers.get("content-type", "").lower()
                        if "application/json" in ct and resp_url.startswith(target_origin):
                            skip_signals = ("analytics", "telemetry", "tracking", "beacon")
                            if any(x in resp_url.lower() for x in skip_signals):
                                return
                            data = await response.json()
                            md = _json_payload_to_markdown(resp_url, data)
                            if md:
                                captured_json_parts.append(md)
                                captured_urls.append(resp_url)
                    except Exception:
                        pass

                page.on("response", _on_response)

                # Step 1: Navigate with domcontentloaded
                await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)

                # Step 2: Wait for body or root element
                with contextlib.suppress(Exception):
                    await page.wait_for_selector("body", timeout=4000)

                # Step 3: Wait for SPA hydration signal or short settle
                with contextlib.suppress(Exception):
                    await page.wait_for_function(
                        """() => {
                            const sel = '#root, #__next, [data-reactroot], [data-v-app]';
                            const root = document.querySelector(sel);
                            const text = root ? root.innerText.trim() : '';
                            return text.length > 50;
                        }""",
                        timeout=3500,
                    )

                # Step 4: Bounded lazy loading via incremental scrolling
                for _ in range(max_scrolls):
                    prev_height = await page.evaluate("document.body.scrollHeight")
                    await page.evaluate("window.scrollBy(0, window.innerHeight)")
                    await asyncio.sleep(0.25)
                    new_height = await page.evaluate("document.body.scrollHeight")
                    if new_height <= prev_height:
                        break

                page_title = await page.title()
                rendered_html = await page.content()

                # Extract readable Markdown from the fully hydrated DOM
                from app.features.documents.extractors.web_scraper import (
                    _extract_dom_markdown,
                )

                _, dom_markdown, _ = _extract_dom_markdown(rendered_html, url)
                api_markdown = "\n\n".join(captured_json_parts)

                return RenderResult(
                    title=page_title or urlparse(url).hostname or "Web Page",
                    markdown=dom_markdown,
                    api_markdown=api_markdown,
                    success=True,
                    captured_endpoints=captured_urls,
                )
            except Exception as e:
                logger.warning("Playwright rendering failed for %s: %s", url, e)
                return RenderResult(
                    title="",
                    markdown="",
                    api_markdown="",
                    success=False,
                    error=str(e),
                )
            finally:
                with contextlib.suppress(Exception):
                    await context.close()

    async def shutdown(self) -> None:
        async with self._lock:
            if self._browser:
                with contextlib.suppress(Exception):
                    await self._browser.close()
                self._browser = None
            if self._playwright_instance:
                with contextlib.suppress(Exception):
                    await self._playwright_instance.stop()
                self._playwright_instance = None


_global_renderer = PlaywrightRenderer()


def get_playwright_renderer() -> PlaywrightRenderer:
    return _global_renderer
