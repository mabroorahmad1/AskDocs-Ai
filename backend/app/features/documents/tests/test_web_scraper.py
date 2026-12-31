from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest
from bs4 import BeautifulSoup

from app.features.documents.extractors.playwright_renderer import (
    _json_payload_to_markdown,
    _scrub_sensitive_data,
    get_playwright_renderer,
)
from app.features.documents.extractors.quality_evaluator import (
    detect_empty_spa_shell,
    evaluate_extraction_quality,
)
from app.features.documents.extractors.web_scraper import (
    _extract_spa_hydration_payloads,
    _html_table_to_markdown,
    _is_bot_challenge,
    scrape_web_url,
    validate_public_url,
)
from app.shared.errors import AppError


def test_validate_public_url_valid() -> None:
    assert validate_public_url("example.com") == "https://example.com"
    assert validate_public_url("https://python.org/doc") == "https://python.org/doc"


def test_validate_public_url_ssrf_blocked() -> None:
    with pytest.raises(AppError) as exc_info:
        validate_public_url("http://localhost:8000")
    assert exc_info.value.code == "SSRF_BLOCKED"

    with pytest.raises(AppError) as exc_info2:
        validate_public_url("http://127.0.0.1")
    assert exc_info2.value.code == "SSRF_BLOCKED"

    with pytest.raises(AppError) as exc_info3:
        validate_public_url("https://example.com:22")
    assert exc_info3.value.code == "SSRF_BLOCKED"


def test_quality_evaluator_empty_shell() -> None:
    html = (
        '<div id="root">'
        "<noscript>You need to enable JavaScript to run this app.</noscript>"
        "</div>"
    )
    text = "You need to enable JavaScript to run this app."
    assessment = evaluate_extraction_quality(text, html)
    assert not assessment.is_acceptable
    assert assessment.is_empty_shell
    assert assessment.failure_reason == "EMPTY_SPA_SHELL"
    assert assessment.score <= 30


def test_quality_evaluator_rich_content() -> None:
    rich_text = (
        "# AskDocs Documentation\n\n"
        "AskDocs is an enterprise-grade document intelligence platform designed for "
        "reliable information retrieval across structured and unstructured data sources.\n\n"
        "## Architecture Overview\n\n"
        "The system operates on a multi-tier pipeline integrating vector search with "
        "dense passage re-ranking and precise citation attribution.\n\n"
        "| Feature | Status |\n"
        "| --- | --- |\n"
        "| PDF Indexing | Production |\n"
        "| Web Scraping | Upgraded |\n\n"
        "- High-concurrency query execution\n"
        "- Zero external data leakage guarantees\n"
    )
    assessment = evaluate_extraction_quality(rich_text)
    assert assessment.is_acceptable
    assert not assessment.is_empty_shell
    assert assessment.score >= 60
    assert assessment.heading_count >= 2


def test_detect_empty_spa_shell() -> None:
    assert detect_empty_spa_shell("Please enable JavaScript to continue")
    assert detect_empty_spa_shell("", '<div id="app"></div>')
    assert not detect_empty_spa_shell(
        "Welcome to our knowledge base article with rich paragraphs."
    )


def test_html_table_to_markdown() -> None:
    html = """
    <table>
      <thead>
        <tr><th>Product</th><th>Price</th></tr>
      </thead>
      <tbody>
        <tr><td>Widget A</td><td>$10.00</td></tr>
        <tr><td>Widget B</td><td>$20.00</td></tr>
      </tbody>
    </table>
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    md = _html_table_to_markdown(table)
    assert "| Product | Price |" in md
    assert "| --- | --- |" in md
    assert "| Widget A | $10.00 |" in md


def test_extract_spa_hydration_payloads() -> None:
    next_data = {
        "props": {
            "pageProps": {
                "title": "Roadmap 2026",
                "description": "Enterprise platform expansion roadmap for next quarter delivery.",
            }
        }
    }
    html = f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(next_data)}</script>'
    soup = BeautifulSoup(html, "html.parser")
    extracted = _extract_spa_hydration_payloads(soup)
    assert "Enterprise platform expansion roadmap" in extracted

    rsc_html = (
        r'<script>self.__next_f.push([1, '
        r'"1:[\"$\",\"p\",null,{\"children\":\"Decentralized identity architecture overview\"}]"'
        r'])</script>'
    )
    soup_rsc = BeautifulSoup(rsc_html, "html.parser")
    extracted_rsc = _extract_spa_hydration_payloads(soup_rsc)
    assert "Decentralized identity architecture" in extracted_rsc


def test_bot_challenge_detection() -> None:
    assert _is_bot_challenge("Attention Required! | Cloudflare")
    assert _is_bot_challenge("Please wait while we verify your request")
    assert _is_bot_challenge("Vercel Security Checkpoint")
    assert not _is_bot_challenge("Welcome to Python Software Foundation")


def test_playwright_data_scrubbing_and_markdown() -> None:
    data = {
        "access_token": "secret_jwt_xyz",
        "api_key": "sk-12345",
        "items": [
            {"id": "p1", "name": "Item One", "price": 100},
            {"id": "p2", "name": "Item Two", "price": 200},
        ],
    }
    scrubbed = _scrub_sensitive_data(data)
    assert "access_token" not in scrubbed
    assert "api_key" not in scrubbed
    assert len(scrubbed["items"]) == 2

    md = _json_payload_to_markdown("https://example.com/api/products", scrubbed["items"])
    assert "### Data from /api/products" in md
    assert "| id | name | price |" in md
    assert "| p1 | Item One | 100 |" in md


def test_playwright_renderer_disabled_by_default() -> None:
    renderer = get_playwright_renderer()
    assert not renderer.is_available()


@pytest.mark.asyncio
async def test_scrape_web_url_direct_success() -> None:
    sample_html = """
    <!DOCTYPE html>
    <html>
      <head><title>Product Documentation</title></head>
      <body>
        <main>
          <h1>Product Overview</h1>
          <p>Definitive guide to using AskDocs document platform.</p>
          <p>Semantic search across PDF and Web resources.</p>
          <h2>Key Capabilities</h2>
          <p>Fast vector search with strict grounding verification.</p>
        </main>
      </body>
    </html>
    """
    with patch(
        "app.features.documents.extractors.web_scraper._fetch_raw_html_with_safe_redirects",
        new=AsyncMock(return_value=(sample_html, 200, None, "https://example.com/docs")),
    ):
        page = await scrape_web_url("https://example.com/docs")
        assert page.url == "https://example.com/docs"
        assert "Product Overview" in page.title or "Product Documentation" in page.title
        assert len(page.pages) >= 1
        assert "Definitive guide" in page.pages[0][1]


@pytest.mark.asyncio
async def test_scrape_web_url_jina_fallback_for_empty_shell() -> None:
    empty_shell_html = (
        '<div id="root"><noscript>Please enable JavaScript to continue</noscript></div>'
    )
    jina_rendered_md = (
        "Title: Single Page Application Portfolio\n\n"
        "Markdown Content:\n"
        "# Single Page Application Portfolio\n\n"
        "Welcome to my full-stack engineering portfolio. Built with modern React and Next.js.\n\n"
        "## Projects\n\n"
        "Developed scalable distributed data pipelines and verified document indexing engines."
    )
    with (
        patch(
            "app.features.documents.extractors.web_scraper.validate_public_url",
            return_value="https://spa-example.com",
        ),
        patch(
            "app.features.documents.extractors.web_scraper._fetch_raw_html_with_safe_redirects",
            new=AsyncMock(return_value=(empty_shell_html, 200, None, "https://spa-example.com")),
        ),
        patch(
            "app.features.documents.extractors.web_scraper._fetch_jina_reader_markdown",
            new=AsyncMock(return_value=jina_rendered_md),
        ),
    ):
        page = await scrape_web_url("https://spa-example.com")
        assert "Portfolio" in page.title
        assert "scalable distributed data pipelines" in page.pages[0][1]


@pytest.mark.asyncio
async def test_scrape_web_url_bot_challenge_blocked() -> None:
    challenge_html = (
        "<html><body><h1>Attention Required! | Cloudflare</h1>"
        "<p>Checking your browser...</p></body></html>"
    )
    with (
        patch(
            "app.features.documents.extractors.web_scraper.validate_public_url",
            return_value="https://protected-site.com",
        ),
        patch(
            "app.features.documents.extractors.web_scraper._fetch_raw_html_with_safe_redirects",
            new=AsyncMock(return_value=(challenge_html, 403, "Forbidden", "https://protected-site.com")),
        ),
    ):
        with pytest.raises(AppError) as exc_info:
            await scrape_web_url("https://protected-site.com")
        assert exc_info.value.code == "BOT_VERIFICATION_REQUIRED"


@pytest.mark.asyncio
async def test_scrape_web_url_connection_dropped_recovers_via_jina() -> None:
    jina_rendered_md = (
        "Title: Restored Documentation\n\n"
        "Markdown Content:\n"
        "# Restored Documentation\n\n"
        "This content was recovered through secondary reader proxy.\n\n"
        "High availability extraction ensures resilience across network dropped connections."
    )
    with (
        patch(
            "app.features.documents.extractors.web_scraper.validate_public_url",
            return_value="https://dropped-connection.com",
        ),
        patch(
            "app.features.documents.extractors.web_scraper._fetch_raw_html_with_safe_redirects",
            new=AsyncMock(
                return_value=(
                    None,
                    None,
                    "Server disconnected without sending a response.",
                    "https://dropped-connection.com",
                )
            ),
        ),
        patch(
            "app.features.documents.extractors.web_scraper._fetch_jina_reader_markdown",
            new=AsyncMock(return_value=jina_rendered_md),
        ),
    ):
        page = await scrape_web_url("https://dropped-connection.com")
        assert "Restored Documentation" in page.title
        assert "secondary reader proxy" in page.pages[0][1]


@pytest.mark.asyncio
async def test_scrape_web_url_connection_dropped_fails_gracefully() -> None:
    with (
        patch(
            "app.features.documents.extractors.web_scraper.validate_public_url",
            return_value="https://hard-blocked.com",
        ),
        patch(
            "app.features.documents.extractors.web_scraper._fetch_raw_html_with_safe_redirects",
            new=AsyncMock(
                return_value=(
                    None,
                    None,
                    "Server disconnected without sending a response.",
                    "https://hard-blocked.com",
                )
            ),
        ),
        patch(
            "app.features.documents.extractors.web_scraper._fetch_jina_reader_markdown",
            new=AsyncMock(return_value=None),
        ),
    ):
        with pytest.raises(AppError) as exc_info:
            await scrape_web_url("https://hard-blocked.com")
        assert exc_info.value.code == "SCRAPE_FETCH_FAILED"
        msg = exc_info.value.message
        assert "The target website closed the connection without responding" in msg
