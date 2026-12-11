"""Root test configuration. Unit tests always run; integration tests need TEST_DATABASE_URL."""

import os

collect_ignore = [] if os.getenv("TEST_DATABASE_URL") else ["integration"]
