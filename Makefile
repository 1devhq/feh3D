CC ?= cc
CFLAGS ?= -O2
PREFIX ?= /usr/local
LDFLAGS ?=
LDLIBS = -lm
VERSION := $(shell cat VERSION)
CODENAME ?= Overclocked ASCII

UNAME_S := $(shell uname -s)
UNAME_M := $(shell uname -m)
ifeq ($(UNAME_S),Darwin)
  LDLIBS += -framework IOKit -framework CoreFoundation
endif

feh3D: fetch.c VERSION Makefile
	$(CC) $(CFLAGS) $(LDFLAGS) -DFETCH_VERSION='"$(VERSION)"' -DFETCH_CODENAME='"$(CODENAME)"' -DFETCH_ARCH='"$(UNAME_M)"' -DFETCH_OS='"$(UNAME_S)"' -o $@ $< $(LDLIBS)

install: feh3D
	install -d $(DESTDIR)$(PREFIX)/bin
	install -m 755 feh3D $(DESTDIR)$(PREFIX)/bin/feh3D
	install -m 755 feh3D-shell $(DESTDIR)$(PREFIX)/bin/feh3D-shell

clean:
	rm -f feh3D tests/shared

tests/shared: tests/shared.c fetch.c Makefile
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $< $(LDLIBS)

test: feh3D tests/shared
	./tests/shared
	python3 tests/posix.py

.PHONY: install clean test
