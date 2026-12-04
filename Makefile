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
	"$(PYTHON)" tests/smoke.py "$(BIN)"

clean:
	rm -rf target
