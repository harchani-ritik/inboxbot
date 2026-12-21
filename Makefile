.PHONY: run ui test web clean

# Triage the sample inbox and write output/results.json and output/report.md
run:
	python3 -m inboxbot

# Build the web UI if needed, then triage and serve it at http://127.0.0.1:8000
ui: web/dist
	python3 -m inboxbot serve

test:
	python3 -m unittest

web/dist: web/package.json web/src web/index.html
	cd web && npm install --no-audit --no-fund && npm run build
	@touch web/dist

clean:
	rm -rf output web/dist
