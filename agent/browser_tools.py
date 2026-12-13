from contextlib import contextmanager, ExitStack
from threading import local

from playwright.sync_api import sync_playwright


_state = local()


@contextmanager
def browser_session():
    """Manage browser resources for one agent request."""

    with ExitStack() as stack:
        _state.stack = stack
        _state.page = None

        try:
            yield
        finally:
            _state.page = None


def open_page(url: str) -> str:
    """Open the allowed game website and observe its content.

    Args:
        url: The website URL to open.
    """

    if url != "https://ttt.puppy9.com/":
        raise ValueError("Website not allowed.")

    if _state.page is None:
        playwright = _state.stack.enter_context(sync_playwright())

        browser = playwright.chromium.launch(headless=False)
        _state.stack.callback(browser.close)

        _state.page = browser.new_page()
        _state.page.set_default_timeout(5000)

    _state.page.goto(url)

    return read_page()


def read_page() -> str:
    """Observe the page and list buttons with their indices."""

    page = getattr(_state, "page", None)

    if page is None:
        raise ValueError("Open a page first.")

    observation = page.locator("body").aria_snapshot()
    buttons = page.locator("button")

    lines = [observation, "\nAvailable buttons:"]

    for i in range(buttons.count()):
        button = buttons.nth(i)

        label = (
            button.inner_text().strip()
            or button.get_attribute("aria-label")
            or "(empty)"
        )

        status = "enabled" if button.is_enabled() else "disabled"

        lines.append(f"[{i}] {label} ({status})")

    return "\n".join(lines)


def click(index: int) -> str:
    """Click a button by its index from the latest observation.

    Args:
        index: The index of an enabled button.
    """

    page = getattr(_state, "page", None)

    if page is None:
        raise ValueError("Open a page first.")

    buttons = page.locator("button")

    if type(index) is not int or not 0 <= index < buttons.count():
        raise ValueError("Invalid button index.")

    button = buttons.nth(index)

    if not button.is_enabled():
        raise ValueError("Button is disabled.")

    button.click()
    page.wait_for_timeout(1000)

    return read_page()