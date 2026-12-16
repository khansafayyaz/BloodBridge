def pytest_addoption(parser):
    # Registered here (not in tests/e2e/) so pytest loads it at start-up.
    parser.addoption(
        "--headless",
        action="store_true",
        default=False,
        help="Run Chrome in headless mode (or set BLOODBRIDGE_HEADLESS=1).",
    )
