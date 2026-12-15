# Copyright: (c) 2026, Potos Project
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Unit tests for the ``projectpotos.base.pcrlock`` helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


_MODULE_PATH = Path(__file__).resolve().parents[4] / "plugins" / "modules" / "pcrlock.py"
_spec = importlib.util.spec_from_file_location("pcrlock_under_test", _MODULE_PATH)
assert _spec is not None and _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXE = "/usr/lib/systemd/systemd-pcrlock"


def test_make_policy_argv_strict_with_pin() -> None:
    argv = mod.build_make_policy_argv(EXE, location="770", pcrs=["7"], strict=True, with_pin=True)
    assert argv == [
        EXE,
        "make-policy",
        "--location=770",
        "--pcr=7",
        "--strict=yes",
        "--recovery-pin=query",
    ]


def test_make_policy_argv_without_pin_leaves_recovery_pin_default() -> None:
    argv = mod.build_make_policy_argv(
        EXE, location="770", pcrs=["7", "4"], strict=False, with_pin=False
    )
    assert argv == [EXE, "make-policy", "--location=770", "--pcr=7", "--pcr=4", "--strict=no"]


def test_make_policy_argv_without_pcrs_lets_pcrlock_choose() -> None:
    argv = mod.build_make_policy_argv(EXE, location="770", pcrs=[], strict=True, with_pin=False)
    assert argv == [EXE, "make-policy", "--location=770"]


def test_lock_argv() -> None:
    assert mod.build_lock_argv(EXE, "secureboot-policy") == [EXE, "lock-secureboot-policy"]


@pytest.mark.parametrize("component", ["", "raw /etc/shadow", "--force", "Secureboot"])
def test_lock_argv_rejects_unexpected_component(component: str) -> None:
    with pytest.raises(ValueError):
        mod.build_lock_argv(EXE, component)


def test_policy_unchanged_detects_skip_message() -> None:
    out = "PCRs in protection mask: 7 (secure-boot-policy)\nPrediction is identical to current policy, skipping update.\n"
    assert mod.policy_unchanged(out)


def test_policy_unchanged_false_when_written() -> None:
    out = "Written new policy to '/var/lib/systemd/pcrlock.json' and digest to TPM2 NV index 0x1ba031f.\n"
    assert not mod.policy_unchanged(out)
