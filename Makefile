.PHONY: up down dev test build-frontend

up:
	docker compose up --build

down:
	docker compose down

dev:
	python run.py

test:
	pytest -v

build-frontend:
	cd frontend && npm run build

