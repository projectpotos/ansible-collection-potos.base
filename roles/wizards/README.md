# projectpotos.base.wizards

Installs step-driven, user-launchable wizards defined in the specs repo.


## Definition

```yaml
# specs repo: files/wizards/heal-disk-unlock.yml
title: Repair disk unlock
description: Re-enrolls the TPM after a firmware update. # optional
icon: /usr/share/potos/logo.png # optional
desktop: true # optional, default true
auth: user # optional, admin (default) | user
steps:
  - id: bao_login
    uses: openbao/login
    input:
      url: https://bao.example.com
  - id: read_passphrase
    uses: openbao/read
    input:
      url: https://bao.example.com
      token: "{{ steps.bao_login.token }}"
      path: "secret/potos/luks/{{ ansible_facts.machine_id }}"
      field: passphrase
  - id: enroll
    uses: luks/tpm_unlock
    input:
      passphrase: "{{ steps.read_passphrase.value }}"
      tpm2_pcrs: ["7"]
      tpm2_public_key: /etc/secureboot/pcr-initrd.pub.pem
      wipe_slots: tpm2
```

The file name is the wizard name and must match `^[a-z0-9-]+$`.
`auth: admin` prompts for an administrator password (polkit
`auth_admin_keep`); `auth: user` lets any active local session start the
wizard without a password.

## Usage

```yaml
# specs repo: inventory/group_vars/laptops.yml
wizards_list:
  - heal-disk-unlock
```

```yaml
# specs repo: runtime.yml
runtypes:
  daily:
    - projectpotos.base.wizards
```

Wizards not in `wizards_list` are removed from the host.

## Variables

See `meta/argument_specs.yml`.
