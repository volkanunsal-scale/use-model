BIN ?= $(HOME)/.local/bin
SCRIPT := $(CURDIR)/use_model.py
NAMES := use-model use

.PHONY: install uninstall test

install:
	@mkdir -p "$(BIN)"
	@for name in $(NAMES); do \
		target="$(BIN)/$$name"; \
		if [ -e "$$target" ] && [ "$$(readlink "$$target")" != "$(SCRIPT)" ]; then \
			echo "$$target already exists; move it away, then run make install again" >&2; exit 1; \
		fi; \
	done
	@for name in $(NAMES); do ln -sfn "$(SCRIPT)" "$(BIN)/$$name"; done
	@echo "installed use and use-model in $(BIN)"

uninstall:
	@for name in $(NAMES); do \
		target="$(BIN)/$$name"; \
		if [ "$$(readlink "$$target")" = "$(SCRIPT)" ]; then rm "$$target"; fi; \
	done

test:
	python3 -B test_use_model.py
