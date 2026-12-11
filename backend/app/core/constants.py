"""Enumerated values shared by models, schemas, engines and tests (no framework imports).
The database enforces the same lists with CHECK constraints."""

GOAL_STATUSES = ("exploring", "active", "paused", "achieved", "archived")
GOAL_IMPORTANCE = ("required", "optional")
# Same scale as profile_skills.proficiency (docs/DEVELOPMENT_STATUS.md D4).
LEVELS = ("learning", "practical_exposure", "verified")

PATH_STATUSES = ("draft", "active", "paused", "completed", "archived")
PATH_SOURCES = ("template", "custom", "ai")
TASK_TYPES = ("learn", "read", "watch", "practice", "exercise", "project", "assessment", "milestone")
TASK_STATUSES = ("todo", "in_progress", "completed", "skipped", "deferred")
RESOURCE_TYPES = ("documentation", "course", "video", "article", "repository", "lab", "exercise", "certification_prep", "book", "other")
DIFFICULTIES = ("beginner", "intermediate", "advanced")
COSTS = ("free", "free_tier", "paid", "unknown")
RESOURCE_STATUSES = ("not_started", "in_progress", "completed")
LINK_STATUSES = ("unchecked", "ok", "redirected", "broken", "blocked")

PROJECT_STATUSES = ("planning", "in_progress", "completed", "archived")
PROJECT_CATEGORIES = ("personal", "academic", "professional", "open_source", "freelance", "hackathon", "other")
CERT_EXPIRING_DAYS = 90  # "expiring soon" window

# Interview preparation (Step 6)
QUESTION_TYPES = ("conceptual", "practical", "scenario", "behavioural", "multiple_choice")
SESSION_KINDS = ("flashcards", "quiz", "assessment", "mock_interview")
SESSION_STATUSES = ("in_progress", "submitted", "expired", "abandoned")
MOCK_TYPES = ("technical", "behavioural", "system_design", "networking_infrastructure", "security_operations", "cloud_devops")
SELF_RATINGS = ("known", "partial", "needs_practice")
