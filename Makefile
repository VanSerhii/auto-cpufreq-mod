NAME    = auto-cpufreq-mod
UUID    = auto-cpufreq-mod@VanSerhii
ID      = io.github.VanSerhii.AutoCpufreqMod
PREFIX ?= /usr
PYTHON ?= python3
LANGS   = $(shell cat po/LINGUAS)
LIB     = $(DESTDIR)$(PREFIX)/lib/$(NAME)
SHARE   = $(DESTDIR)$(PREFIX)/share

all: build/$(ID).desktop build/$(ID).policy \
     $(LANGS:%=build/locale/%/LC_MESSAGES/$(NAME).mo)

build/locale/%/LC_MESSAGES/$(NAME).mo: po/%.po
	mkdir -p $(@D)
	msgfmt --check -o $@ $<

build/$(ID).desktop: data/$(ID).desktop.in $(LANGS:%=po/%.po)
	mkdir -p build
	msgfmt --desktop --template=$< -d po -o $@

build/$(ID).policy: data/$(ID).policy.in
	mkdir -p build
	cp $< $@

check:
	$(PYTHON) -B -m pytest -q -p no:cacheprovider tests

pot:
	xgettext -L Python -k_ --from-code=UTF-8 --package-name=$(NAME) -o po/$(NAME).pot -f po/POTFILES
	xgettext -j -L JavaScript -k_ --from-code=UTF-8 -o po/$(NAME).pot extension/extension.js extension/art.js
	xgettext -j -L Desktop --from-code=UTF-8 -o po/$(NAME).pot data/$(ID).desktop.in
	# "80 %" in a text is no format of Python.
	sed -i 's/, python-format\b//; s/^#$$//' po/$(NAME).pot
	for lang in $(LANGS); do msgmerge -q -U --no-fuzzy-matching --backup=none po/$$lang.po po/$(NAME).pot; done

install: all
	install -Dm644 -t $(SHARE)/gnome-shell/extensions/$(UUID) extension/*.js extension/metadata.json extension/stylesheet.css
	install -d $(LIB)/acfm/hw $(LIB)/acfm/core $(LIB)/acfm/ui
	install -m644 acfm/*.py $(LIB)/acfm/
	install -m644 acfm/hw/*.py $(LIB)/acfm/hw/
	install -m644 acfm/core/*.py $(LIB)/acfm/core/
	install -m644 acfm/ui/*.py $(LIB)/acfm/ui/
	install -Dm755 data/$(NAME) $(DESTDIR)$(PREFIX)/bin/$(NAME)
	install -Dm755 data/$(NAME)-daemon $(DESTDIR)$(PREFIX)/libexec/$(NAME)-daemon
	install -Dm644 data/$(NAME)-dell.service $(DESTDIR)$(PREFIX)/lib/systemd/system/$(NAME)-dell.service
	install -Dm644 data/$(NAME)-unload@.service $(DESTDIR)$(PREFIX)/lib/systemd/system/$(NAME)-unload@.service
	install -Dm755 data/$(NAME)-update $(DESTDIR)$(PREFIX)/libexec/$(NAME)-update
	install -Dm755 data/$(NAME)-source $(DESTDIR)$(PREFIX)/libexec/$(NAME)-source
	install -Dm644 data/$(NAME).sources $(SHARE)/$(NAME)/$(NAME).sources
	# The public key is there only in a release; see tools/release-key.sh.
	if [ -s data/$(NAME).asc ]; then \
	  install -Dm644 data/$(NAME).asc $(SHARE)/keyrings/$(NAME).asc; fi
	install -Dm644 build/$(ID).desktop $(SHARE)/applications/$(ID).desktop
	install -Dm644 build/$(ID).policy $(SHARE)/polkit-1/actions/$(ID).policy
	install -Dm644 data/$(ID).metainfo.xml $(SHARE)/metainfo/$(ID).metainfo.xml
	install -Dm644 data/$(ID).mime.xml $(SHARE)/mime/packages/$(ID).xml
	install -Dm644 data/$(ID).conf $(SHARE)/dbus-1/system.d/$(ID).conf
	install -Dm644 data/$(ID).Daemon.service $(SHARE)/dbus-1/system-services/$(ID).Daemon.service
	install -Dm644 data/icons/hicolor/256x256/apps/$(ID).png $(SHARE)/icons/hicolor/256x256/apps/$(ID).png
	for icon in data/icons/hicolor/scalable/actions/*.svg; do \
	  install -Dm644 $$icon $(SHARE)/icons/hicolor/scalable/actions/$$(basename $$icon); done
	for lang in $(LANGS); do \
	  install -Dm644 build/locale/$$lang/LC_MESSAGES/$(NAME).mo \
	    $(SHARE)/locale/$$lang/LC_MESSAGES/$(NAME).mo; done

clean:
	rm -rf build
	find acfm tests -name __pycache__ -prune -exec rm -rf {} +

.PHONY: all check pot install clean
