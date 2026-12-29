import os
from pathlib import Path
import subprocess
import sys

import pytest

from netexpand import cli


def run_module(network, stdout=subprocess.PIPE):
    return subprocess.run(
        [sys.executable, '-m', 'netexpand', network],
        cwd=Path(__file__).resolve().parents[1] / 'src',
        stdout=stdout, stderr=subprocess.PIPE, text=True, timeout=10,
    )


def test_module_entry_point():
    result = run_module('10.0.0.0/30')
    assert result.returncode == 0
    assert result.stdout.splitlines() == ['10.0.0.1', '10.0.0.2']
    assert result.stderr == ''


@pytest.mark.parametrize('network', ['10.0.0.0/30', '10.0.0.0/16'])
def test_closed_pipe(network):
    # Cover both a failure at the final flush and one during streaming.
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, 'wb') as pipe:
        result = run_module(network, stdout=pipe)
    assert result.returncode == 1
    assert result.stderr == ''


def test_keyboard_interrupt(monkeypatch):
    def interrupt(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, 'get_components', interrupt)
    with pytest.raises(SystemExit) as exc:
        cli.main(['10.0.0.0/30'])
    assert exc.value.code == 130


def test_randomize_limit(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(['-r', '10.0.0.0-10.1.0.0'])
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert captured.out == ''
    assert '65536' in captured.err


def test_memory_error_propagates(monkeypatch):
    def out_of_memory(*args):
        raise MemoryError

    monkeypatch.setattr(cli, 'get_components', out_of_memory)
    with pytest.raises(MemoryError):
        cli.main(['10.0.0.0/30'])
