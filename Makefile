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
	"$(PYTHON)" tests/smoke.py "$(BIN)"

clean:
	rm -rf target
