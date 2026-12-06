.PHONY: run local test bench
run:            ## one command: build container, run tests + end-to-end demo (~10 s)
	docker build -t yubi-bond-engine . && docker run --rm yubi-bond-engine
local:          ## same without Docker (Python 3.12, stdlib only)
	PYTHONPATH=src python3 -m unittest discover -s tests && PYTHONPATH=src python3 -m bondengine.cli demo
test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v
bench:
	PYTHONPATH=src python3 -m bondengine.cli bench --workers 4
