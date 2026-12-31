from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import re
import socket
import unicodedata
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.features.documents.extractors.playwright_renderer import get_playwright_renderer
from app.features.documents.extractors.quality_evaluator import (
    evaluate_extraction_quality,
)
from app.shared.errors import AppError

logger = logging.getLogger(__name__)

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_CHROME_HEADERS = {
    "User-Agent": _USER_AGENT,
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,image/apng,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Sec-Ch-Ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Upgrade-Insecure-Requests": "1",
}

_SAFARI_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
}

_FIREFOX_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Upgrade-Insecure-Requests": "1",
}

_BROWSER_HEADERS = _CHROME_HEADERS

_BOT_CHALLENGE_SIGNALS = (
    "just a moment...",
    "verify you are human",
    "checking your browser",
    "security checkpoint",
    "vercel security",
    "deployment protection",
    "protected by vercel",
    "vercel-challenge",
    "cf-turnstile",
    "challenge-platform",
    "attention required! | cloudflare",
    "ddos protection by cloudflare",
    "security check to access",
    "recaptcha",
    "hcaptcha",
    "please enable javascript and cookies to continue",
    "access denied | www.",
    "please wait while we verify your request",
)

_BOT_CHALLENGE_ERROR = (
    "This website is protected by an automated bot verification challenge "
    "('Verify you are human' / Cloudflare). Automated scrapers cannot bypass "
    "this challenge. Please copy the text directly or upload a document."
)

_VERCEL_CHALLENGE_ERROR = (
    "This site is protected by Vercel Security / Deployment Protection ('Security Checkpoint'). "
    "To index your portfolio: In your Vercel Project Dashboard, navigate to "
    "Settings -> Security -> Attack Challenge Mode (or Deployment Protection) and disable it, "
    "or copy and paste your portfolio text directly."
)

_ALLOWED_PORTS = {80, 443, 8080, 8443}


@dataclass(frozen=True)
class ScrapedWebPage:
    url: str
    title: str
    pages: list[tuple[int, str]]
    total_chars: int


def normalize_input_url(raw_url: str) -> str:
    url = raw_url.strip()
    if not url:
        raise AppError(400, "INVALID_URL", "URL cannot be empty")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = f"https://{url}"
    return url


def validate_public_url(raw_url: str) -> str:
    url = normalize_input_url(raw_url)
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise AppError(400, "INVALID_URL", "Only valid http:// and https:// URLs are supported")

    if parsed.port and parsed.port not in _ALLOWED_PORTS:
        msg = f"Port {parsed.port} is restricted. Only standard web ports are supported."
        raise AppError(400, "SSRF_BLOCKED", msg)

    hostname = parsed.hostname.lower()
    if (
        hostname in ("localhost", "0.0.0.0", "127.0.0.1", "::1")
        or hostname.endswith(".local")
        or hostname in ("metadata.google.internal", "instance-data")
    ):
        raise AppError(400, "SSRF_BLOCKED", "Scraping local or internal addresses is forbidden")

    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise AppError(400, "DNS_RESOLUTION_FAILED", f"Could not resolve host: {hostname}") from e

    for item in addr_info:
        ip_str = item[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast:
            raise AppError(
                400, "SSRF_BLOCKED", "Target URL resolves to a restricted loopback/link-local IP"
            )
        if ip_obj.is_private and not (
            isinstance(ip_obj, ipaddress.IPv4Address)
            and ip_obj in ipaddress.IPv4Network("198.18.0.0/15")
        ):
            raise AppError(
                400,
                "SSRF_BLOCKED",
                "Target URL resolves to a restricted private network IP address",
            )
    return url


def _is_bot_challenge(text: str, html: str = "") -> bool:
    content_sample = f"{text[:5000]} {html[:5000]}".lower()
    return any(sig in content_sample for sig in _BOT_CHALLENGE_SIGNALS)


def _is_css_or_code(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    if "{" in stripped and "}" in stripped and (";" in stripped or ":" in stripped):
        return True
    css_prefixes = (
        "@media",
        "@keyframes",
        "@import",
        "<style",
        "<script",
        "<svg",
        "var(",
        "<path",
    )
    if stripped.startswith(css_prefixes):
        return True
    css_signals = (
        "margin:",
        "padding:",
        "display:",
        "font-size:",
        "color:",
        "background:",
        "width:",
        "height:",
        "border:",
        "rgba(",
        "opacity:",
        "!important",
        "border-radius:",
        "align-items:",
        "-webkit-",
        "calc(",
        "linear-gradient(",
        "tabindex=",
        "data-element=",
    )
    return any(s in stripped for s in css_signals)


def _html_table_to_markdown(table_tag: Any) -> str:
    rows: list[list[str]] = []
    for tr in table_tag.find_all("tr"):
        cells = tr.find_all(["th", "td"])
        if not cells:
            continue
        row_cells = [
            " ".join(cell.get_text(" ").split()).replace("|", "\\|")
            for cell in cells
        ]
        if any(row_cells):
            rows.append(row_cells)

    if not rows:
        return ""

    max_cols = max(len(r) for r in rows)
    normalized = [r + [""] * (max_cols - len(r)) for r in rows]
    header = normalized[0]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for r in normalized[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def _extract_json_strings(node: Any, collected: list[str]) -> None:
    if isinstance(node, str):
        cleaned = node.strip()
        if (
            len(cleaned) >= 20
            and not cleaned.startswith(("http://", "https://", "/", "{", "[", "<"))
            and " " in cleaned
            and not _is_css_or_code(cleaned)
        ):
            collected.append(cleaned)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in (
                "script",
                "style",
                "className",
                "id",
                "href",
                "src",
                "svg",
                "path",
                "d",
                "styles",
                "css",
                "theme",
                "class",
                "rules",
                "sheet",
            ):
                _extract_json_strings(v, collected)
    elif isinstance(node, list):
        for item in node:
            _extract_json_strings(item, collected)


def _extract_metadata_and_jsonld(soup: BeautifulSoup) -> str:
    meta_parts: list[str] = []

    for meta in soup.find_all("meta"):
        name = str(meta.get("name") or meta.get("property") or "").lower()
        content = str(meta.get("content") or "").strip()
        if not content or len(content) < 10:
            continue
        if name in (
            "description",
            "og:title",
            "og:description",
            "twitter:title",
            "twitter:description",
            "keywords",
            "author",
            "application-name",
        ):
            meta_parts.append(f"- **{name}**: {content}")

    for ld_script in soup.find_all("script", type="application/ld+json"):
        ld_text = ld_script.get_text().strip()
        if ld_text:
            try:
                ld_data = json.loads(ld_text)
                ld_strings: list[str] = []
                _extract_json_strings(ld_data, ld_strings)
                meta_parts.extend(ld_strings)
            except Exception:
                pass

    return "\n".join(dict.fromkeys(meta_parts)).strip()


def _extract_spa_hydration_payloads(soup: BeautifulSoup) -> str:
    sections: list[str] = []

    # 1. Next.js Pages Router (__NEXT_DATA__)
    next_data_tag = soup.find("script", id="__NEXT_DATA__")
    if next_data_tag:
        nd_text = next_data_tag.get_text().strip()
        if nd_text:
            try:
                data = json.loads(nd_text)
                strings: list[str] = []
                _extract_json_strings(data.get("props", {}), strings)
                if strings:
                    sections.append("\n\n".join(dict.fromkeys(strings)))
            except Exception:
                pass

    # 2. Next.js App Router RSC payload (self.__next_f.push)
    rsc_parts: list[str] = []
    for script in soup.find_all("script"):
        script_text = script.get_text() or ""
        if "__next_f.push" in script_text:
            matches = re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', script_text)
            for m in matches:
                try:
                    unquoted = bytes(m, "utf-8").decode("unicode_escape")
                except Exception:
                    unquoted = m
                unquoted = unquoted.strip()

                if "{" in unquoted or "[" in unquoted:
                    try:
                        clean_json = unquoted
                        if ":" in clean_json and clean_json[0].isdigit():
                            clean_json = clean_json.split(":", 1)[1]
                        parsed_chunk = json.loads(clean_json)
                        _extract_json_strings(parsed_chunk, rsc_parts)
                    except Exception:
                        rsc_strings = re.findall(r'"([^"\\]{15,500})"', unquoted)
                        for s in rsc_strings:
                            if " " in s and not _is_css_or_code(s):
                                rsc_parts.append(s)
                elif (
                    len(unquoted) >= 20
                    and " " in unquoted
                    and not unquoted.startswith("http")
                    and not _is_css_or_code(unquoted)
                ):
                    rsc_parts.append(unquoted)
    if rsc_parts:
        sections.append("\n\n".join(dict.fromkeys(rsc_parts)))

    return "\n\n".join(sections).strip()


def _extract_dom_markdown(html: str, url: str) -> tuple[str, str, list[str]]:
    import trafilatura

    soup = BeautifulSoup(html, "html.parser")
    title = (
        (soup.title.string.strip() if soup.title and soup.title.string else "")
        or urlparse(url).hostname
        or "Scraped Web Page"
    )

    script_srcs: list[str] = []
    for s in soup.find_all("script", src=True):
        src = str(s.get("src") or "").strip()
        if src:
            script_srcs.append(urljoin(url, src))

    meta_text = _extract_metadata_and_jsonld(soup)
    spa_text = _extract_spa_hydration_payloads(soup)

    table_blocks: list[str] = []
    for table_tag in soup.find_all("table"):
        md_table = _html_table_to_markdown(table_tag)
        if md_table:
            table_blocks.append(md_table)
        table_tag.decompose()

    extracted_md = (
        trafilatura.extract(
            html,
            url=url,
            include_tables=True,
            include_formatting=True,
            include_links=False,
            favor_recall=True,
            output_format="markdown",
        )
        or ""
    )

    if len(extracted_md.strip()) < 300:
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        dom_lines: list[str] = []
        dom_tags = [
            "h1", "h2", "h3", "h4", "h5", "h6",
            "p", "li", "td", "th", "blockquote", "article", "section",
        ]
        for elem in soup.find_all(dom_tags):
            txt = " ".join(elem.get_text(" ").split())
            if len(txt) < 3 or _is_css_or_code(txt):
                continue
            if elem.name in ("h1", "h2", "h3", "h4", "h5", "h6"):
                level = int(elem.name[1])
                dom_lines.append(f"{'#' * level} {txt}")
            elif elem.name == "li":
                dom_lines.append(f"- {txt}")
            else:
                dom_lines.append(txt)

        if not dom_lines and not table_blocks:
            raw_body_text = " ".join(soup.get_text(" ").split())
            if raw_body_text and not _is_css_or_code(raw_body_text):
                dom_lines.append(raw_body_text)

        fallback_dom = "\n\n".join(dict.fromkeys(dom_lines))
        combined = "\n\n".join(
            part for part in (
                extracted_md, fallback_dom, *table_blocks, spa_text, meta_text
            ) if part
        )
        return title, combined.strip(), script_srcs

    parts = [extracted_md]
    for tbl in table_blocks:
        if tbl not in extracted_md:
            parts.append(tbl)
    if spa_text and spa_text not in extracted_md:
        parts.append(spa_text)
    if meta_text and len(extracted_md) < 800:
        parts.append(meta_text)

    return title, "\n\n".join(parts).strip(), script_srcs


async def _fetch_jina_reader_markdown(url: str) -> str | None:
    settings = get_settings()
    if not settings.jina_reader_enabled:
        return None

    jina_headers = {
        "User-Agent": _USER_AGENT,
        "Accept": "text/plain, text/markdown;q=0.9, */*;q=0.8",
        "X-Return-Format": "markdown",
        "X-With-Generated-Alt": "true",
    }
    if getattr(settings, "jina_api_key", None):
        jina_headers["Authorization"] = f"Bearer {settings.jina_api_key}"

    jina_url = f"https://r.jina.ai/{url}"
    try:
        async with httpx.AsyncClient(
            timeout=settings.jina_reader_timeout_s,
            follow_redirects=True,
            http2=True,
            headers=jina_headers,
        ) as client:
            resp = await client.get(jina_url)
            if resp.status_code == 200 and len(resp.text.strip()) >= 80:
                return resp.text.strip()

            logger.info(
                "Jina reader GET returned status %s (%d bytes) for %s",
                resp.status_code,
                len(resp.text),
                url,
            )

            # If GET failed (e.g. rate limit, 422, or url encoding error), try POST endpoint
            if resp.status_code != 429:
                post_headers = {"Content-Type": "application/json", **jina_headers}
                post_resp = await client.post(
                    "https://r.jina.ai/",
                    json={"url": url},
                    headers=post_headers,
                )
                if post_resp.status_code == 200 and len(post_resp.text.strip()) >= 80:
                    return post_resp.text.strip()
                logger.info(
                    "Jina reader POST returned status %s (%d bytes) for %s",
                    post_resp.status_code,
                    len(post_resp.text),
                    url,
                )
    except Exception as e:
        logger.warning("Jina reader fallback failed for %s: %s", url, e)
    return None


async def _extract_strings_from_spa_bundles(
    script_urls: list[str], client: httpx.AsyncClient
) -> str:
    collected: list[str] = []
    for s_url in script_urls[:3]:
        try:
            resp = await client.get(s_url, timeout=8.0)
            if resp.status_code != 200 or len(resp.text) > 3_500_000:
                continue
            js_text = resp.text

            # 1. Search for i18n translation objects or dictionary phrases
            i18n_pat = (
                r'["\'](?:title|description|label|heading|message)["\']:\s*'
                r'["\']([^"\'\\]{15,200})["\']'
            )
            i18n_matches = re.findall(i18n_pat, js_text)
            for m in i18n_matches:
                cleaned = m.strip()
                if not _is_css_or_code(cleaned) and " " in cleaned:
                    collected.append(cleaned)

            # 2. Search for readable prose sentences
            candidates = re.findall(r'["\']([A-Z][^"\'\\]{30,400})["\']', js_text)
            for c in candidates:
                if (
                    " " in c
                    and c.count(" ") >= 4
                    and not any(
                        tok in c
                        for tok in (
                            "function(",
                            "return ",
                            "Object.",
                            "prototype",
                            "__esModule",
                            "webpack",
                            "http://",
                            "https://",
                            "stroke-",
                            "fill-",
                            "className",
                        )
                    )
                ):
                    collected.append(c.strip())
        except Exception:
            continue

    unique = list(dict.fromkeys(collected))[:150]
    return "\n\n".join(unique)


async def _fetch_raw_html_with_safe_redirects(
    start_url: str,
) -> tuple[str | None, int | None, str | None, str]:
    max_redirects = 5
    header_profiles = [_CHROME_HEADERS, _SAFARI_HEADERS, _FIREFOX_HEADERS]
    last_error: str | None = None
    last_status: int | None = None
    final_url = start_url

    for profile in header_profiles:
        current_url = start_url
        redirect_failed = False
        for _ in range(max_redirects):
            try:
                limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
                async with httpx.AsyncClient(
                    timeout=12.0,
                    follow_redirects=False,
                    verify=True,
                    http2=True,
                    limits=limits,
                    headers=profile,
                ) as client:
                    resp = await client.get(current_url)

                    if 300 <= resp.status_code < 400 and "location" in resp.headers:
                        redirect_target = urljoin(current_url, resp.headers["location"])
                        current_url = validate_public_url(redirect_target)
                        final_url = current_url
                        continue

                    final_url = current_url
                    if resp.status_code < 400:
                        return resp.text, resp.status_code, None, final_url

                    last_status = resp.status_code
                    last_error = f"HTTP {resp.status_code}"
                    break
            except Exception as e:
                last_error = str(e)
                redirect_failed = True
                logger.info(
                    "Direct fetch attempt failed for %s: %s",
                    current_url,
                    e,
                )
                break

        if not redirect_failed and last_status in (401, 403, 429, 503):
            break

    return None, last_status, last_error or "Connection failed", final_url


async def scrape_web_url(raw_url: str, custom_title: str | None = None) -> ScrapedWebPage:
    """
    Multi-tier web extraction pipeline:
    1. HTTPX direct fetch with strict SSRF & redirect validation.
    2. Trafilatura and BeautifulSoup extraction (HTML tables to Markdown).
    3. Next.js hydration (__NEXT_DATA__) and App Router RSC payload extraction.
    4. Quality evaluation of direct extraction.
    5. Jina Reader fallback (when quality is insufficient or direct fetch blocked).
    6. Dedicated Playwright renderer (when available and prior tiers insufficient).
    7. JavaScript bundle scanning as final fallback.
    """
    settings = get_settings()
    url = await asyncio.to_thread(validate_public_url, raw_url)

    html, status_code, fetch_err, final_url = await _fetch_raw_html_with_safe_redirects(url)
    page_title = custom_title or urlparse(final_url).hostname or "Scraped Web Page"
    extracted_text = ""
    script_srcs: list[str] = []

    # Check for Vercel / Cloudflare anti-bot challenge on direct fetch
    is_direct_blocked = bool(
        status_code in (401, 403, 429, 503)
        or (html and _is_bot_challenge(html[:5000], html))
    )

    # Steps 2 & 3: Trafilatura + BeautifulSoup + Next.js Hydration & RSC extraction
    if html and not is_direct_blocked:
        page_title, extracted_text, script_srcs = await asyncio.to_thread(
            _extract_dom_markdown, html, final_url
        )
        if _is_bot_challenge(extracted_text):
            is_direct_blocked = True
            extracted_text = ""

    # Step 4: Evaluate extraction quality of direct fetch
    quality = evaluate_extraction_quality(extracted_text, html or "")

    # Step 5: Jina Reader fallback if direct fetch blocked or quality failed
    if is_direct_blocked or not quality.is_acceptable or quality.is_empty_shell:
        jina_md = await _fetch_jina_reader_markdown(final_url)
        if jina_md:
            if _is_bot_challenge(jina_md):
                is_vercel = bool("vercel" in final_url.lower() or "vercel" in jina_md.lower())
                if is_vercel:
                    raise AppError(403, "VERCEL_PROTECTION_BLOCKED", _VERCEL_CHALLENGE_ERROR)
                raise AppError(403, "BOT_VERIFICATION_REQUIRED", _BOT_CHALLENGE_ERROR)

            m_title = re.search(r"^Title:\s*(.+)$", jina_md, re.MULTILINE)
            if m_title and (not custom_title or page_title == urlparse(final_url).hostname):
                page_title = m_title.group(1).strip()

            cleaned_jina = (
                re.split(
                    r"Markdown Content:\s*", jina_md, maxsplit=1, flags=re.IGNORECASE
                )[-1].strip()
                if "Markdown Content:" in jina_md
                else jina_md
            )

            jina_quality = evaluate_extraction_quality(cleaned_jina)
            if jina_quality.score > quality.score:
                extracted_text = cleaned_jina
                quality = jina_quality

    # Check if direct fetch was challenge-blocked and Jina could not help
    if is_direct_blocked and not extracted_text.strip():
        is_vercel = bool("vercel" in final_url.lower() or (html and "vercel" in html.lower()))
        if is_vercel:
            raise AppError(403, "VERCEL_PROTECTION_BLOCKED", _VERCEL_CHALLENGE_ERROR)
        raise AppError(403, "BOT_VERIFICATION_REQUIRED", _BOT_CHALLENGE_ERROR)

    # Step 6: Playwright renderer (only when previous methods fail and renderer is available)
    renderer = get_playwright_renderer()
    if (not quality.is_acceptable or quality.is_empty_shell) and renderer.is_available():
        render_res = await renderer.render_and_extract(final_url)
        if (
            render_res
            and render_res.success
            and render_res.markdown
            and not _is_bot_challenge(render_res.markdown)
        ):
            combined_pw = render_res.markdown
            if render_res.api_markdown:
                combined_pw = (
                    f"{combined_pw}\n\n## Captured API Data\n{render_res.api_markdown}"
                )
            pw_quality = evaluate_extraction_quality(combined_pw)
            if pw_quality.score > quality.score:
                extracted_text = combined_pw
                quality = pw_quality
                if render_res.title and not custom_title:
                    page_title = render_res.title

    # Step 7: JavaScript Bundle Introspection as final fallback
    if (len(extracted_text.strip()) < 150 or quality.is_empty_shell) and script_srcs:
        try:
            async with httpx.AsyncClient(
                timeout=8.0, follow_redirects=True, headers=_BROWSER_HEADERS
            ) as client:
                bundle_text = await _extract_strings_from_spa_bundles(script_srcs, client)
                if bundle_text:
                    extracted_text = f"{extracted_text}\n\n{bundle_text}".strip()
        except Exception:
            pass

    # Final bot challenge verification
    if _is_bot_challenge(extracted_text):
        is_vercel = bool("vercel" in final_url.lower() or "vercel" in extracted_text.lower())
        if is_vercel:
            raise AppError(403, "VERCEL_PROTECTION_BLOCKED", _VERCEL_CHALLENGE_ERROR)
        raise AppError(403, "BOT_VERIFICATION_REQUIRED", _BOT_CHALLENGE_ERROR)

    if not html and not extracted_text.strip():
        if status_code:
            raise AppError(
                400,
                "SCRAPE_HTTP_ERROR",
                f"Website blocked or rejected the request (HTTP {status_code})",
            )
        err_msg = fetch_err or "Unknown network error"
        if "Server disconnected without sending a response" in err_msg:
            err_msg = (
                "The target website closed the connection without responding. "
                "The site may be rejecting automated connections or cloud hosting IP addresses."
            )
        raise AppError(
            400,
            "SCRAPE_FETCH_FAILED",
            f"Could not connect to URL ({err_msg})",
        )

    # Normalization & Virtual Page Segmentation for RAG Chunking
    clean_text = unicodedata.normalize("NFKC", extracted_text)
    clean_text = "".join(
        c for c in clean_text if unicodedata.category(c) != "Cc" or c in ("\n", "\t", "\r")
    ).strip()

    final_title = (custom_title or page_title or final_url).strip()[:160]
    if len(clean_text) < 20:
        clean_text = (
            f"Web page at {final_url} ({final_title}). "
            "This page primarily renders dynamic client-side application interface elements."
        )

    if len(clean_text) > settings.max_extracted_characters:
        clean_text = clean_text[: settings.max_extracted_characters]

    header_banner = f"# {final_title}\nSource URL: {final_url}\n\n"
    full_content = header_banner + clean_text

    paragraphs = [p.strip() for p in re.split(r"\n\n+", full_content) if p.strip()]
    pages: list[tuple[int, str]] = []
    curr: list[str] = []
    curr_len = 0
    page_idx = 1

    for para in paragraphs:
        if curr_len + len(para) > 3000 and curr:
            pages.append((page_idx, "\n\n".join(curr)))
            page_idx += 1
            curr = [para]
            curr_len = len(para)
        else:
            curr.append(para)
            curr_len += len(para)

    if curr:
        pages.append((page_idx, "\n\n".join(curr)))

    return ScrapedWebPage(
        url=final_url,
        title=final_title,
        pages=pages or [(1, full_content)],
        total_chars=len(full_content),
    )
