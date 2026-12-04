# ==============================================================================
# Local dev
# ==============================================================================
.PHONY: dev dev-stop

dev: ## Start the API
	uv run python manage.py runserver 8000

dev-stop: ## Stop the local API
	@pkill -f "manage.py runserver" || true
