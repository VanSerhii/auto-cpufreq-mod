#!/bin/sh
# make-repository.sh DIR: turns the package in DIR into a source for apt.
# The secret key comes from the variable APT_KEY.
set -e
cd "$1"
GNUPGHOME=$(mktemp -d); export GNUPGHOME
trap 'gpgconf --kill all; rm -rf "$GNUPGHOME"' EXIT
printf '%s\n' "$APT_KEY" | gpg --batch --quiet --import
apt-ftparchive packages . | sed 's,^Filename: \./,Filename: ,' > Packages
apt-ftparchive -o APT::FTPArchive::Release::Origin="auto-cpufreq mod" \
    -o APT::FTPArchive::Release::Label="auto-cpufreq mod" \
    -o APT::FTPArchive::Release::Architectures=all \
    -o APT::FTPArchive::Release::Patterns=Packages release . > "$GNUPGHOME/Release"
gpg --batch --yes --clearsign --digest-algo SHA512 -o InRelease "$GNUPGHOME/Release"
