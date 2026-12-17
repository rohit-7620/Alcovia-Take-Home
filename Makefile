.PHONY: install run test clean

install:
	pip install -r requirements.txt

run:
	uvicorn app.main:app --port 8000 --reload

test:
	pytest -v

clean:
	rm -rf __pycache__ .pytest_cache
	rm -f actions_log.jsonl
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
