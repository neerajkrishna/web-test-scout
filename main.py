"""
CLI entry point.

Usage:
    python main.py --url https://example.com
    python main.py --url https://example.com --max-pages 15 --output my_tests.py
"""

import argparse
import asyncio
import json
import os
import sys

from scraper import scrape, save_scraped_data
from rag import build_index
from test_generator import generate_tests


def parse_args():
    p = argparse.ArgumentParser(description="Scout a website and generate Playwright tests")
    p.add_argument("--url", required=True, help="Base URL to scout")
    p.add_argument("--max-pages", type=int, default=10, help="Max pages to crawl (default: 10)")
    p.add_argument("--output", default="generated_tests.py", help="Output test file path")
    p.add_argument("--skip-scrape", action="store_true", help="Re-use existing scraped_data.json")
    p.add_argument("--chroma-dir", default="./chroma_db", help="ChromaDB persistence directory")
    p.add_argument("--screenshot-dir", default="./screenshots", help="Screenshot output directory")
    return p.parse_args()


def main():
    args = parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Error: ANTHROPIC_API_KEY environment variable is not set.")

    # ── Step 1: Scrape ──────────────────────────────────────────────────────
    scraped_path = "scraped_data.json"
    if args.skip_scrape and os.path.exists(scraped_path):
        print(f"Loading existing scraped data from {scraped_path}")
        with open(scraped_path) as f:
            pages = json.load(f)
    else:
        print(f"\n[1/3] Scouting {args.url} (max {args.max_pages} pages)...")
        pages_raw = asyncio.run(
            scrape(args.url, max_pages=args.max_pages, screenshot_dir=args.screenshot_dir)
        )
        save_scraped_data(pages_raw, scraped_path)
        with open(scraped_path) as f:
            pages = json.load(f)

    # ── Step 2: Build RAG index ─────────────────────────────────────────────
    print(f"\n[2/3] Building RAG index ({len(pages)} pages)...")
    collection = build_index(pages, persist_dir=args.chroma_dir)

    # ── Step 3: Generate tests ──────────────────────────────────────────────
    print(f"\n[3/3] Generating Playwright tests for {args.url}...")
    generate_tests(collection, base_url=args.url, output_path=args.output)

    print(f"\nDone! Run your tests with:")
    print(f"  pytest {args.output} --headed")


if __name__ == "__main__":
    main()
