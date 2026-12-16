CC ?= cc
CFLAGS ?= -O2
PREFIX ?= /usr
LDFLAGS ?=
LDLIBS = -lm -lz
VERSION := $(shell cat VERSION)
CODENAME ?= Overclocked ASCII

UNAME_S := $(shell uname -s)
UNAME_M := $(shell uname -m)
ifeq ($(UNAME_S),Darwin)
  LDLIBS += -framework IOKit -framework CoreFoundation
endif

feh3D: fetch.c terminal_graphics.h image_logo.h media_input.h VERSION Makefile
	$(CC) $(CFLAGS) $(LDFLAGS) -DFETCH_VERSION='"$(VERSION)"' -DFETCH_CODENAME='"$(CODENAME)"' -DFETCH_ARCH='"$(UNAME_M)"' -DFETCH_OS='"$(UNAME_S)"' -o $@ $< $(LDLIBS)

# Atomic replacement avoids "Text file busy" when upgrading a running binary.
install: feh3D
	install -d "$(DESTDIR)$(PREFIX)/bin"
	install -m 755 feh3D "$(DESTDIR)$(PREFIX)/bin/.feh3D.new"
	mv -f "$(DESTDIR)$(PREFIX)/bin/.feh3D.new" "$(DESTDIR)$(PREFIX)/bin/feh3D"
	@# On case-insensitive macOS filesystems feh3D and feh3d are one file.
	@# Do NOT replace that binary with a symlink to itself.
	@if [ -e "$(DESTDIR)$(PREFIX)/bin/feh3d" ] && \
	   [ ! -L "$(DESTDIR)$(PREFIX)/bin/feh3d" ] && \
	   cmp -s "$(DESTDIR)$(PREFIX)/bin/feh3D" "$(DESTDIR)$(PREFIX)/bin/feh3d"; then \
	  :; \
	else \
	  ln -sfn feh3D "$(DESTDIR)$(PREFIX)/bin/feh3d"; \
	fi

# Upgrade a previous installation after updating this source checkout.
# When migrating Linux's old /usr/local/bin install to /usr/bin,
# remove only legacy executables positively identified as feh3D.
upgrade: feh3D
	$(MAKE) --no-print-directory install DESTDIR="$(DESTDIR)" PREFIX="$(PREFIX)"
	@if [ "$(PREFIX)" = "/usr" ]; then \
	  legacy="$(DESTDIR)/usr/local/bin"; \
	  if [ -f "$$legacy/feh3D" ] && [ ! -L "$$legacy/feh3D" ] && \
	     "$$legacy/feh3D" --version 2>/dev/null | grep -q '^feh3D '; then \
	    rm -f "$$legacy/feh3D"; \
	    echo "Removed verified legacy $$legacy/feh3D"; \
	  fi; \
	  if [ -L "$$legacy/feh3d" ] && [ "$$(readlink "$$legacy/feh3d")" = "feh3D" ] && \
	     [ ! -e "$$legacy/feh3d" ]; then \
	    rm -f "$$legacy/feh3d"; \
	  fi; \
	fi

clean:
	rm -f feh3D tests/shared

tests/shared: tests/shared.c fetch.c terminal_graphics.h image_logo.h media_input.h Makefile
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $< $(LDLIBS)

test: feh3D tests/shared
	./tests/shared
	python3 tests/posix.py
	$(MAKE) test-install
	$(MAKE) test-upgrade

test-install: feh3D
	rm -rf tests/.install-stage
	$(MAKE) --no-print-directory install DESTDIR=$(CURDIR)/tests/.install-stage
	test -x tests/.install-stage$(PREFIX)/bin/feh3D
	test -x tests/.install-stage$(PREFIX)/bin/feh3d
	tests/.install-stage$(PREFIX)/bin/feh3d --version >/dev/null
	rm -rf tests/.install-stage

test-upgrade: feh3D
	rm -rf tests/.upgrade-stage
	install -d tests/.upgrade-stage/usr/local/bin
	printf '#!/bin/sh\nprintf "feh3D 1.0.0 legacy\\n"\n' > tests/.upgrade-stage/usr/local/bin/feh3D
	chmod +x tests/.upgrade-stage/usr/local/bin/feh3D
	ln -s feh3D tests/.upgrade-stage/usr/local/bin/feh3d
	$(MAKE) --no-print-directory upgrade PREFIX=/usr DESTDIR="$(CURDIR)/tests/.upgrade-stage"
	test -x tests/.upgrade-stage/usr/bin/feh3D
	test -x tests/.upgrade-stage/usr/bin/feh3d
	tests/.upgrade-stage/usr/bin/feh3d --version >/dev/null
	test ! -e tests/.upgrade-stage/usr/local/bin/feh3D
	test ! -L tests/.upgrade-stage/usr/local/bin/feh3d
	rm -rf tests/.upgrade-stage

.PHONY: install upgrade clean test test-install test-upgrade
