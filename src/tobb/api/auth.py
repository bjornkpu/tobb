"""Browser-based TOBB authentication via Playwright.

The TOBB SPA uses OIDC with two tokens:
- id_token (cookie `id_token_hint`) — identifies the user, ~30 day lifetime
- access_token (type `at+jwt`) — authorizes API calls, ~1 hour lifetime

The access_token is never stored in a cookie — it lives only in the SPA's
JavaScript memory and is attached to XHR/fetch requests as a Bearer header.
We intercept outgoing API requests after login to capture it.
"""

import asyncio

from playwright.async_api import Page, async_playwright


async def _intercept_access_token(page: Page, timeout_ms: int = 10_000) -> str | None:
    """Wait for the SPA to make an API call and capture the Bearer token."""
    import time

    captured: list[str] = []

    def on_request(request):
        auth = request.headers.get("authorization", "")
        if auth.startswith("Bearer ") and len(auth) > 50 and "api.bbld.io" in request.url:
            captured.append(auth.removeprefix("Bearer "))

    page.on("request", on_request)

    start = time.time()
    while (time.time() - start) < (timeout_ms / 1000) and not captured:
        await page.wait_for_timeout(200)

    page.remove_listener("request", on_request)
    return captured[0] if captured else None


async def authenticate_browser(
    username: str, password: str, *, headless: bool = False
) -> str:
    """Open browser, log in to TOBB portal, capture access token.

    Intercepts the Bearer token from outgoing API requests the SPA makes
    after a successful login.

    Returns the JWT access token string.
    Raises ValueError on failure.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context()
        page = await context.new_page()
        try:
            await page.goto("https://tobb.bbl.no/portal", timeout=15_000)

            selector = 'button:has-text("Logg inn med brukernavn og passord")'
            await page.wait_for_selector(selector, timeout=10_000)
            await page.click(selector)

            await page.wait_for_selector('input[name="username"]', timeout=10_000)
            await page.fill('input[name="username"]', username)
            await page.fill('input[name="password"]', password)
            await page.click('button[type="submit"]')

            await page.wait_for_url(
                lambda url: "tobb.bbl.no/portal" in str(url)
                and "idgateway.bbl.no" not in str(url),
                timeout=15_000,
            )

            # The SPA makes API calls after redirect — intercept the Bearer token
            token = await _intercept_access_token(page, timeout_ms=10_000)
            if not token:
                raise ValueError(
                    "Could not capture access token from API requests. "
                    "The SPA may not have made any API calls after login."
                )
            return token
        finally:
            await browser.close()


def login(username: str, password: str, *, headless: bool = False) -> str:
    """Synchronous convenience wrapper around authenticate_browser."""
    return asyncio.run(authenticate_browser(username, password, headless=headless))
