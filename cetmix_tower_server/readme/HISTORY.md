## 18.0.4.4.0 (2026-12-23)

- Features: Secret values can belong to a jet. A jet value is used first for that jet's commands, flight plans and files, followed by the server and partner, server, partner and global values. The partner is the jet's partner, or the server's partner when the jet has none. Jet values are managed in the Secrets tab of the jet, are deleted with the jet, and are not copied when a jet is cloned. Duplicating a key no longer copies its secret values. server_validate_secret accepts an optional jet reference. (5727)


## 18.0.4.3.0 (2026-12-21)

- Features: Add optional durable Jet backups and Git Project snapshots, with restore into a
  new Jet, Root-only configuration, scheduled and command triggers, waypoint
  integration, deletion plans and retention.

  Breaking external API change: start(), finish() and record() on flight-plan and
  command logs are now private to in-process Python. XML-RPC/JSON-RPC scripts must
  use supported execution methods instead of creating or finishing logs directly.
  Jet create_backup() is also private to in-process callers. (5711)


## 18.0.4.2.0 (2026-11-17)

- Features: Python commands get flight_plan_log, the log of the flight plan they run in, to read the results of the previous lines. Extra keyword arguments of a command run now reach the Python command evaluation context, so that other modules can add their own objects to it. (5573)


## 18.0.4.1.1 (2026-11-17)

- Features: Added the "Open jets" link to the server kanban card. (5736)


## 18.0.4.1.0 (2026-11-12)

- Features: Generate SSH key pairs (Ed25519, ECDSA, RSA) on the SSH Key form and show the public key. Requires paramiko 5.1.0 or later: upgrade it before updating the module, or the update fails with "External dependency version mismatch". paramiko 5 drops SHA-1 key exchange, SHA-1 RSA signatures (`ssh-rsa`) and group-exchange moduli below 2048 bits, so servers that offer only these must be updated (for example, to Ed25519 keys or SHA-2 algorithms) before Tower can connect to them. (3688)


## 18.0.4.0.1 (2026-11-10)

- Bugfixes: Reject untrusted SSH hosts for command and file sessions while allowing unauthenticated host-key discovery. (5717)


## 18.0.4.0.0 (2026-11-09)

- Features: Environments: tag Server, Jet Template and global variable values with environments such as Production or Development, and set an Environment on each Jet. A Jet uses the values tagged with its environment, or the untagged ones. Jet Templates can require an environment, with a default one for jets created by jet requests. (5708)


## 18.0.3.3.0 (2026-11-06)

- Features: Jet Template: add the editable Allowed Variables field. It is computed from what the template uses and narrows variable pickers in Jet Template, Jet, Create Jet and Clone Jet screens. An empty list allows all variables. (5707)


## 18.0.3.0.4 (2026-10-15)

- Bugfixes: Allow adding a custom value on a scheduled task without a name. (5687)


## 18.0.3.0.0 (2026-09-16)

- Features: Extract access groups, menus, tags, vault and mixins into ``cetmix_tower_base``.

  Upgrade with ``-u cetmix_tower_server`` (or ``-i cetmix_tower_base -u all``).
  A plain ``-u all`` does not install the new dependency. ``cetmix_portal_base``
  and any custom module that references ``cetmix_tower_server.group_*``,
  ``menu_settings`` or ``ir_module_category_tower`` must be updated at the same
  time. (5622)


## 18.0.2.1.1 (2026-09-15)

- Features: Modules can add command actions by extending `_get_command_runners()` together with `_selection_action()`. (5621)


## 18.0.2.1.0 (2026-09-14)

- Features: Allow a later module to defer command execution (queue job, external worker) without copying SSH preparation, double-finishing logs, or forcing nested flight plans to run synchronously. (5596)


## 18.0.2.0.2 (2026-08-30)

- Bugfixes: Remove the deprecated 'template' method from the 're' lib import (3973)


## 18.0.2.0.1 (2026-08-28)

- Bugfixes: Fix rendering of server-only secrets when uploading files. (5574)


## 18.0.2.0.0 (2026-04-07)

- Features: Jets! (4700)


## 18.0.1.0.11 (2026-03-10)

- Bugfixes: Last flight plan line post-run action was not triggered correctly. (5120)


## 18.0.1.0.10 (2026-03-10)

- Features: Improve the 'File using template' command flow, fix the flight plan line view layout. (5197)


## 18.0.1.0.9 (2026-02-19)

- Features: Blacklist filter for Python commands, value checker for Vault. (5253)


## 18.0.1.0.7 (2026-02-05)

- Features: Scheduled tasks: allow to select specific days of week. (5190)

- Bugfixes: Ensure custom values can be updated even if not provided initially. (5175)


## 18.0.1.0.6 (2026-01-20)

- Bugfixes: Make pre-defined messages and command help translatable again. (5174)


## 18.0.1.0.4 (2025-12-23)

- Bugfixes: Handle malformed expressions in flight plan line conditions. (5154)


## 18.0.1.0.3 (2025-12-17)

- Features: Parse empty or missing key values as 'None' instead of leaving key reference as is. (5134)
- Features: Improve search views, implement the search panel for selected views. (5139)

- Bugfixes: Custom values in flight plan are lost in a skipped command and are not available after it. (5129)


## 18.0.1.0.2 (2025-12-08)

- Bugfixes: Make variables selectable in scheduled tasks (5105)
- Bugfixes: Save correct error message in log when SSH connection fails. (5109)
