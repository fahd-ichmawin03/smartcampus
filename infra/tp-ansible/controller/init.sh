#!/bin/sh
set -eu
umask 077
install -d -m 0700 /secrets
if [ ! -e /secrets/id_ed25519 ]; then
    ssh-keygen -q -t ed25519 -N '' -C 'deploy@smartcampus-tp7' -f /secrets/id_ed25519
    echo 'Paire Ed25519 du TP7 créée dans le volume Linux.'
fi
if [ ! -e /secrets/vault-pass ]; then
    test ! -e group_vars/web/vault.yml || { echo 'Restaurer le volume Vault existant.' >&2; exit 1; }
    python3 -c 'import secrets; print(secrets.token_urlsafe(40))' > /secrets/vault-pass
fi
chmod 0600 /secrets/id_ed25519 /secrets/vault-pass
umask 022
exec "$@"
