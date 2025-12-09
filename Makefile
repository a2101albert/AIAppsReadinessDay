.PHONY: install lint lint-fix format typecheck check test dev clean help index

# Default target
help:
	@echo "Available targets:"
	@echo "  install    - Install dependencies including dev tools"
	@echo "  lint       - Run ruff linter"
	@echo "  lint-fix   - Run ruff linter with auto-fix"
	@echo "  format     - Format code with ruff"
	@echo "  typecheck  - Run mypy type checker"
	@echo "  check      - Run all checks (lint + typecheck)"
	@echo "  test       - Run pytest"
	@echo "  dev        - Start development server"
	@echo "  index      - Create/update Azure AI Search index and ingest documents"
	@echo "  clean      - Remove cache files"

# Install dependencies
install:
	uv sync --all-extras

# Linting with ruff
lint:
	uv run ruff check app/ tests/

lint-fix:
	uv run ruff check app/ tests/ --fix

# Formatting with ruff
format:
	uv run ruff format app/ tests/

# Type checking with mypy
typecheck:
	uv run mypy app/

# Run all checks
check: lint typecheck

# Run tests
test:
	uv run pytest tests/ -v

# Start development server
dev:
	uv run uvicorn app.main:app --reload

# Create/update Azure AI Search index and ingest documents
index:
	uv run python infra/ingest_search.py

# Clean cache files
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
