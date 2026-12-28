.PHONY: run test bench lean

run:
	uvicorn logicsynth_api.app:app --reload --port 8000

test:
	python3 -m unittest discover -s tests -v

bench:
	python3 bench/run_experiments.py

lean:
	cd lean && lake build
