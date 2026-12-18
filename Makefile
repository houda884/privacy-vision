.PHONY: install test lint security demo-video run up down events gate
install:        ## environnement PC (affichage fenêtre inclus)
	pip install -r requirements.txt -r requirements-dev.txt
	pip install -e . --no-deps
	python scripts/download_models.py
test:
	pytest -q
lint:
	ruff check src mlops scripts tests
security:
	bandit -ll -r src mlops scripts && pip-audit -r requirements-core.txt -r requirements-api.txt
demo-video:
	python scripts/make_demo_video.py --out samples/synthetic.mp4
run:            ## nécessite samples/demo.mp4 (voir docs/DATA.md)
	python -m privacyvision run --config configs/cameras.yaml --display
events:
	python mlops/eval_events.py
up:
	./scripts/init_secrets.sh || true
	docker compose up -d --build
down:
	docker compose down
