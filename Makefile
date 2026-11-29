.DEFAULT_GOAL := production

PYTHON ?= python3
FREECAD_PYTHON ?= python3
PYTHONPATH ?= /usr/lib/freecad/lib
export PYTHONPATH
OUTPUT ?= build/release
CASE_EXPORT_DIR ?=
REQUIRE_CLEAN ?= 0

.PHONY: production revision test

# Build in a temporary project; never rewrite the editable KiCad files.
production:
	$(PYTHON) scripts/build-production.py "$(OUTPUT)" \
		--freecad-python "$(FREECAD_PYTHON)" \
		$(if $(CASE_EXPORT_DIR),--case-dir "$(CASE_EXPORT_DIR)") \
		$(if $(filter 1,$(REQUIRE_CLEAN)),--require-clean)

revision:
	@$(PYTHON) -c 'import subprocess; print(subprocess.check_output(["git", "describe", "--tags", "--dirty"], text=True).strip().removeprefix("v"))'

test:
	$(PYTHON) -m unittest discover -s tests -v
