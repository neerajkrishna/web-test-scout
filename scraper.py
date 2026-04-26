"""
Playwright-based website scraper.
Crawls a site up to a configurable depth, extracts page structure,
interactive elements, and text content.
"""

import asyncio
import json
from dataclasses import dataclass, field, asdict
from urllib.parse import urljoin, urlparse

from playwright.async_api import async_playwright, Page


@dataclass
class PageData:
    url: str
    title: str
    headings: list[str] = field(default_factory=list)
    links: list[dict] = field(default_factory=list)
    buttons: list[dict] = field(default_factory=list)
    inputs: list[dict] = field(default_factory=list)
    forms: list[dict] = field(default_factory=list)
    text_content: str = ""
    screenshot_path: str = ""


async def _extract_page_data(page: Page, url: str, screenshot_dir: str) -> PageData:
    await page.goto(url, wait_until="domcontentloaded", timeout=30000)
    await page.wait_for_load_state("networkidle", timeout=10000)

    title = await page.title()

    headings = await page.evaluate("""
        () => Array.from(document.querySelectorAll('h1,h2,h3,h4,h5,h6'))
                    .map(h => h.innerText.trim())
                    .filter(t => t.length > 0)
    """)

    links = await page.evaluate("""
        () => Array.from(document.querySelectorAll('a[href]'))
                    .map(a => ({ text: a.innerText.trim(), href: a.href }))
                    .filter(l => l.text.length > 0)
    """)

    buttons = await page.evaluate("""
        () => Array.from(document.querySelectorAll('button, [role="button"], input[type="submit"], input[type="button"]'))
                    .map(b => ({ text: (b.innerText || b.value || '').trim(), type: b.type || 'button', id: b.id, name: b.name }))
    """)

    inputs = await page.evaluate("""
        () => Array.from(document.querySelectorAll('input, textarea, select'))
                    .map(i => ({ type: i.type || i.tagName.toLowerCase(), id: i.id, name: i.name, placeholder: i.placeholder || '', label: i.labels?.[0]?.innerText || '' }))
    """)

    forms = await page.evaluate("""
        () => Array.from(document.querySelectorAll('form'))
                    .map(f => ({ id: f.id, action: f.action, method: f.method, fieldCount: f.elements.length }))
    """)

    text_content = await page.evaluate("""
        () => document.body.innerText.replace(/\\s+/g, ' ').trim().slice(0, 3000)
    """)

    safe_name = urlparse(url).path.strip("/").replace("/", "_") or "home"
    screenshot_path = f"{screenshot_dir}/{safe_name}.png"
    await page.screenshot(path=screenshot_path, full_page=True)

    return PageData(
        url=url,
        title=title,
        headings=headings,
        links=links,
        buttons=buttons,
        inputs=inputs,
        forms=forms,
        text_content=text_content,
        screenshot_path=screenshot_path,
    )


def _same_origin(base: str, href: str) -> bool:
    try:
        return urlparse(base).netloc == urlparse(href).netloc
    except Exception:
        return False


async def scrape(base_url: str, max_pages: int = 10, screenshot_dir: str = "screenshots") -> list[PageData]:
    import os
    os.makedirs(screenshot_dir, exist_ok=True)

    visited: set[str] = set()
    queue: list[str] = [base_url]
    results: list[PageData] = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (compatible; WebTestScout/1.0)"
        )
        page = await context.new_page()

        while queue and len(visited) < max_pages:
            url = queue.pop(0)
            if url in visited:
                continue
            visited.add(url)

            print(f"  Scraping: {url}")
            try:
                data = await _extract_page_data(page, url, screenshot_dir)
                results.append(data)

                for link in data.links:
                    href = link.get("href", "")
                    if href and _same_origin(base_url, href) and href not in visited:
                        queue.append(href)
            except Exception as e:
                print(f"  [warn] Failed {url}: {e}")

        await browser.close()

    return results


def save_scraped_data(pages: list[PageData], path: str = "scraped_data.json"):
    with open(path, "w") as f:
        json.dump([asdict(p) for p in pages], f, indent=2)
    print(f"Saved {len(pages)} pages to {path}")


if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"
    pages = asyncio.run(scrape(url, max_pages=5))
    save_scraped_data(pages)
