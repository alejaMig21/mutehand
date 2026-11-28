"""Where the Knowledge screen is, for the browser tests of every screen that leads there."""


def knowledge_screen(page):
    page.get_by_test_id("tab-knowledge").click()
    page.get_by_role("heading", name="Knowledge", exact=True).wait_for()


def step_row(page, name):
    return page.get_by_test_id(f"step-row-{name}")


def open_step(page, name):
    step_row(page, name).click()
    card = page.get_by_test_id(f"step-card-{name}")
    card.locator("[data-testid^=tech-]").first.wait_for()  # the detail has been read
    return card


def technology(card, app):
    return card.get_by_test_id(f"tech-{app}")
