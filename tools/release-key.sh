#!/bin/sh
# Once, on the computer of the owner: makes the key that signs the releases, so that
# Ubuntu accepts new versions among its own updates. The secret half goes to GitHub only.
set -e
umask 077
file="$HOME/auto-cpufreq-mod-release-key.txt"
page="https://github.com/VanSerhii/auto-cpufreq-mod/settings/secrets/actions/new"
if [ -e "$file" ]; then
    echo "Ключ уже есть: $file"
    echo "Новый не создан: с другим ключом обновления у пользователей остановятся."
else
    GNUPGHOME=$(mktemp -d); export GNUPGHOME
    trap 'gpgconf --kill all; rm -rf "$GNUPGHOME"' EXIT
    gpg --batch --quiet --passphrase '' --quick-generate-key \
        'auto-cpufreq mod releases <VanSerhii@users.noreply.github.com>' ed25519 sign never
    gpg --batch --armor --export-secret-keys > "$file"
    echo "Ключ создан: $file"
fi
cat <<TEXT

1. Откроются этот файл и страница GitHub.
2. Name:   APT_KEY
   Secret: весь текст файла, вместе с первой и последней строкой.
3. Нажмите Add secret.

Файл сохраните в надёжном месте и никому не отправляйте.
TEXT
xdg-open "$file" >/dev/null 2>&1 || true
xdg-open "$page" >/dev/null 2>&1 || echo "$page"
