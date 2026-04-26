"""
Uses Claude to generate Playwright test cases from RAG context.
"""

import os
import anthropic
import chromadb

from rag import build_context

SYSTEM_PROMPT = """You are an expert QA engineer specializing in Playwright end-to-end tests.
Given scraped website data, generate comprehensive, runnable Playwright tests in Python (pytest-playwright).

Rules:
- Use `playwright` fixtures from pytest-playwright (page, browser, context)
- Cover: page load, navigation, form interactions, button clicks, key user flows
- Use data-testid selectors when available; fall back to role/text selectors
- Each test function must be independent (no shared state)
- Include assertions: expect(page).to_have_title(), expect(locator).to_be_visible(), etc.
- Output ONLY valid Python code, no markdown fences, no explanations outside comments
"""


def generate_tests(
    collection: chromadb.Collection,
    base_url: str,
    output_path: str = "generated_tests.py",
) -> str:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    queries = [
        "page navigation links menus",
        "form inputs submit buttons login signup",
        "interactive elements buttons actions",
        "page titles headings content",
        "error states validation",
    ]

    context = build_context(collection, queries, n_per_query=4)

    user_message = f"""Website base URL: {base_url}

Scraped website data:
{context}

Generate a complete Playwright test file (pytest-playwright) for this website.
Include tests for all major pages, user flows, and interactive elements found in the data above."""

    print("Calling Claude to generate tests...")
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    test_code = response.content[0].text

    # Strip accidental markdown fences if Claude adds them
    if test_code.startswith("```"):
        lines = test_code.split("\n")
        test_code = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])

    with open(output_path, "w") as f:
        f.write(test_code)

    print(f"Tests written to {output_path}")
    return test_code
