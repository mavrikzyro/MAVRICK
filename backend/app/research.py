import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

import httpx
import trafilatura
from ddgs import DDGS


MAX_PAGE_SIZE = 2 * 1024 * 1024


def _search_sync(query: str, max_results: int = 5) -> list[dict]:
    results = []

    with DDGS() as ddgs:
        search_results = ddgs.text(
            query,
            max_results=max_results,
            safesearch="moderate",
        )

        for item in search_results:
            results.append({
                "title": item.get("title", ""),
                "url": item.get("href", ""),
                "snippet": item.get("body", ""),
            })

    return results


async def search_web(query: str, max_results: int = 5) -> list[dict]:
    query = query.strip()

    if not query:
        raise ValueError("Search query cannot be empty.")

    max_results = max(1, min(max_results, 10))

    return await asyncio.to_thread(
        _search_sync,
        query,
        max_results,
    )


def _validate_public_host(hostname: str) -> None:
    """Reject localhost and hostnames resolving to non-public IP addresses."""

    try:
        addresses = socket.getaddrinfo(
            hostname,
            None,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        raise ValueError("Could not resolve webpage hostname.") from exc

    if not addresses:
        raise ValueError("Webpage hostname has no valid IP address.")

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])

        if not ip.is_global:
            raise ValueError("Private or non-public network addresses are not allowed.")


async def read_webpage(url: str) -> dict:
    """Download and extract readable text from a public webpage."""

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only HTTP and HTTPS webpages are supported.")

    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid webpage URL.")

    if parsed.port not in (None, 80, 443):
        raise ValueError("Custom webpage ports are not allowed.")

    await asyncio.to_thread(_validate_public_host, parsed.hostname)

    timeout = httpx.Timeout(15.0, connect=8.0)

    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
        headers={
            "User-Agent": "MAVRICK-Research/0.1",
            "Accept": "text/html,application/xhtml+xml",
        },
    ) as client:

        async with client.stream("GET", url) as response:
            if response.is_redirect:
                raise ValueError(
                    "The webpage requires a redirect. Redirect handling is not yet enabled."
                )

            response.raise_for_status()

            content_type = response.headers.get("content-type", "").lower()

            if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                raise ValueError("The URL does not return an HTML webpage.")

            content_length = response.headers.get("content-length")

            if content_length and int(content_length) > MAX_PAGE_SIZE:
                raise ValueError("Webpage exceeds the 2 MB download limit.")

            chunks = []
            total_size = 0

            async for chunk in response.aiter_bytes():
                total_size += len(chunk)

                if total_size > MAX_PAGE_SIZE:
                    raise ValueError("Webpage exceeds the 2 MB download limit.")

                chunks.append(chunk)

    html = b"".join(chunks)

    extracted = await asyncio.to_thread(
        trafilatura.extract,
        html,
        include_comments=False,
        include_tables=True,
        favor_precision=True,
    )

    if not extracted:
        raise ValueError("Could not extract readable text from this webpage.")

    metadata = trafilatura.extract_metadata(html)

    return {
        "url": url,
        "title": metadata.title if metadata else None,
        "text": extracted[:20000],
        "characters": len(extracted),
    }
