from __future__ import annotations

from typing import Any

from app.threads_parser import extract_payloads, parse_json_text

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
RESPONSE_MARKERS = ("thread_items", "text_post_app_info")
SCROLL_PIXELS = 2600


def collect_payloads_sync(url: str, scroll_rounds: int = 6, timeout_ms: int = 30000) -> tuple[list[Any], str]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [], "Chưa cài Playwright. Chạy: pip install playwright rồi playwright install chromium"

    payloads: list[Any] = []

    def on_response(response: Any) -> None:
        target = response.url
        if "graphql" not in target and "/api/" not in target:
            return
        try:
            body = response.text()
        except Exception:
            return
        if not any(marker in body for marker in RESPONSE_MARKERS):
            return
        payload = parse_json_text(body)
        if payload is not None:
            payloads.append(payload)

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    user_agent=USER_AGENT,
                    locale="vi-VN",
                    viewport={"width": 1280, "height": 1600},
                )
                page = context.new_page()
                page.on("response", on_response)
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                page.wait_for_timeout(2500)
                for _ in range(max(0, scroll_rounds)):
                    page.mouse.wheel(0, SCROLL_PIXELS)
                    page.wait_for_timeout(900)
                payloads.extend(extract_payloads(page.content()))
            finally:
                browser.close()
    except Exception as exc:
        first_line = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
        return payloads, f"Trình duyệt ngầm không chạy được ({first_line}). Nếu chưa cài trình duyệt, chạy: playwright install chromium"

    return payloads, ""
