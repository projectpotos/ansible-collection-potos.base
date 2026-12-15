#!/usr/bin/python

# Copyright: (c) 2026, Potos Project
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Manage a ``systemd-pcrlock`` TPM2 policy."""

from __future__ import annotations


DOCUMENTATION = r"""
---
module: pcrlock
short_description: Manage a systemd-pcrlock TPM2 policy
version_added: "0.4.0"
description:
  - O(action=is_supported) reports whether the system can use systemd-pcrlock.
  - O(action=lock) writes the C(.pcrlock) files describing the current boot for O(components).
  - O(action=make_policy) predicts the PCR values and stores the policy in a TPM2 NV index.
    An existing policy is updated in place, so LUKS slots enrolled against it keep working.
options:
  action:
    description: Operation to perform.
    type: str
    default: make_policy
    choices: [is_supported, lock, make_policy]
  components:
    description: Components to lock, each passed as C(systemd-pcrlock lock-<component>).
    type: list
    elements: str
    default: []
  pcrs:
    description:
      - PCRs the policy covers.
      - With an empty list systemd-pcrlock picks every PCR it fully recognizes.
    type: list
    elements: str
    default: []
  strict:
    description: Fail when one of O(pcrs) cannot be included in the policy.
    type: bool
    default: true
  location:
    description: Component name up to which the event log is evaluated.
    type: str
    default: "770"
  recovery_pin:
    description:
      - Recovery PIN of the NV index.
      - Sets the PIN when the policy is created.
      - Authorizes the update when the current boot no longer satisfies the existing policy.
    type: str
author:
  - Project Potos (@projectpotos)
"""

EXAMPLES = r"""
- name: Lock the Secure Boot state of the current boot
  projectpotos.base.pcrlock:
    action: lock
    components: [secureboot-policy, secureboot-authority]

- name: Create or repair the policy
  projectpotos.base.pcrlock:
    action: make_policy
    pcrs: ["7"]
    recovery_pin: "{{ pin }}"
  no_log: true
"""

RETURN = r"""
supported:
  description: Whether systemd-pcrlock is usable here.
  type: bool
  returned: when action=is_supported
policy:
  description: Path of the policy file.
  type: str
  returned: when action=make_policy
"""

import re

from ansible.module_utils.basic import AnsibleModule


POLICY_PATH = "/var/lib/systemd/pcrlock.json"
_COMPONENT_RE = re.compile(r"^[a-z][a-z-]*$")


def build_lock_argv(exe: str, component: str) -> list[str]:
    """Build the ``systemd-pcrlock lock-<component>`` argv."""
    if not _COMPONENT_RE.match(component):
        raise ValueError(f"invalid pcrlock component: {component!r}")
    return [exe, f"lock-{component}"]


def build_make_policy_argv(
    exe: str, *, location: str, pcrs: list[str], strict: bool, with_pin: bool
) -> list[str]:
    """Build the ``systemd-pcrlock make-policy`` argv."""
    argv = [exe, "make-policy", f"--location={location}"]
    if pcrs:
        argv += [f"--pcr={pcr}" for pcr in pcrs]
        argv.append(f"--strict={'yes' if strict else 'no'}")
    if with_pin:
        argv.append("--recovery-pin=query")
    return argv


def policy_unchanged(output: str) -> bool:
    """Whether make-policy reported that the stored policy already matches."""
    return "identical to current policy" in output


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            "action": {
                "type": "str",
                "default": "make_policy",
                "choices": ["is_supported", "lock", "make_policy"],
            },
            "components": {"type": "list", "elements": "str", "default": []},
            "pcrs": {"type": "list", "elements": "str", "default": []},
            "strict": {"type": "bool", "default": True},
            "location": {"type": "str", "default": "770"},
            "recovery_pin": {"type": "str", "no_log": True},
        },
        required_if=[["action", "lock", ["components"]]],
        supports_check_mode=False,
    )
    action = module.params["action"]
    exe = module.get_bin_path("systemd-pcrlock", opt_dirs=["/usr/lib/systemd"])

    if action == "is_supported":
        if not exe:
            module.exit_json(changed=False, supported=False, msg="systemd-pcrlock not found")
        rc, out, err = module.run_command([exe, "is-supported"])
        module.exit_json(changed=False, supported=rc == 0, msg=(out or err).strip())

    if not exe:
        module.fail_json(msg="systemd-pcrlock not found")

    if action == "lock":
        for component in module.params["components"]:
            try:
                argv = build_lock_argv(exe, component)
            except ValueError as exc:
                module.fail_json(msg=str(exc))
            rc, _out, err = module.run_command(argv)
            if rc != 0:
                module.fail_json(msg=f"systemd-pcrlock lock-{component} failed: {err.strip()}")
        module.exit_json(changed=True)

    pin = module.params["recovery_pin"]
    argv = build_make_policy_argv(
        exe,
        location=module.params["location"],
        pcrs=module.params["pcrs"],
        strict=module.params["strict"],
        with_pin=bool(pin),
    )
    rc, out, err = module.run_command(argv, environ_update={"PIN": pin} if pin else None)
    if rc != 0:
        module.fail_json(msg=f"systemd-pcrlock make-policy failed: {err.strip()}")
    module.exit_json(changed=not policy_unchanged(out + err), policy=POLICY_PATH)


if __name__ == "__main__":
    main()
