ifeq ($(OS),Windows_NT)
  EXEEXT = .exe
  PYTHON ?= python
else
  PYTHON ?= python3
endif

ZOV ?= zov$(EXEEXT)
ZOVFLAGS ?=
BIN := target/zovlint$(EXEEXT)

.PHONY: all test clean

all:
	"$(ZOV)" build $(ZOVFLAGS)

test: all
	"$(ZOV)" test src/edit_plan.zov
	ZOV="$(ZOV)" "$(PYTHON)" tests/smoke.py "$(BIN)"
	ZOV="$(ZOV)" "$(PYTHON)" tests/semantic.py "$(BIN)"
	ZOV="$(ZOV)" "$(PYTHON)" tests/validation.py "$(BIN)"

clean:
	rm -rf target
