'''Runs every script in examples/ in its own process, so the tutorials' code keeps working.'''
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / 'examples').glob('*/[0-9]*.py'))

# would make examples use real accounts or files
SETTINGS = ('CLOUDFLARE_API_TOKEN', 'CLOUDFLARE_ACCOUNT_ID', 'MAIL_FROM', 'MAIL_TO', 'CERT_FILE', 'KEY_FILE')


def freePort():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@pytest.mark.parametrize('path', EXAMPLES, ids=lambda path: path.name)
def test_example_runs(path, tmp_path):
    env = {name: value for name, value in os.environ.items() if name not in SETTINGS}
    env.update(
        PORT=str(freePort()), PYTHONIOENCODING='utf-8', TMPDIR=str(tmp_path),
        NO_PROXY='127.0.0.1,localhost', no_proxy='127.0.0.1,localhost',
    )
    result = subprocess.run(
        [sys.executable, str(path)], capture_output=True, encoding='utf-8', env=env, cwd=tmp_path, timeout=60,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Traceback' not in result.stderr, result.stderr


def test_every_tutorial_has_an_example():
    tutorials = {path.name[:2] for path in (ROOT / 'docs' / 'tutorials').glob('*/[0-9]*.md')}

    assert tutorials and tutorials == {path.name[:2] for path in EXAMPLES}
