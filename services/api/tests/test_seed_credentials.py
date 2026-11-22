import json

import pytest

from app.seed import ACCOUNTS, load_seed_passwords


def test_seed_credentials_can_be_supplied_by_secret_environment_variable(monkeypatch, tmp_path):
    passwords = {account[0]: f'password-{index}' for index, account in enumerate(ACCOUNTS)}
    secret_file = tmp_path / 'unused.json'
    monkeypatch.setenv('SEED_CREDENTIALS_JSON', json.dumps(passwords))
    monkeypatch.setenv('SEED_CREDENTIALS_FILE', str(secret_file))

    assert load_seed_passwords() == passwords
    assert not secret_file.exists()


def test_seed_credentials_reject_missing_accounts(monkeypatch):
    monkeypatch.setenv('SEED_CREDENTIALS_JSON', json.dumps({'admin@actionloop.local': 'password'}))

    with pytest.raises(RuntimeError, match='every synthetic account'):
        load_seed_passwords()
