

# Odoo bases server management tool
<!-- /!\ Non OCA Context : Set here the badge of your runbot / runboat instance. -->
[![Runboat](https://img.shields.io/badge/runboat-Try%20me-875A7B.png)](https://testit.cetmix.com/webui/builds.html?repo=cetmix/cetmix-tower&target_branch=18.0)
[![Pre-commit Status](https://github.com/cetmix/cetmix-tower/actions/workflows/pre-commit.yml/badge.svg?branch=18.0)](https://github.com/cetmix/cetmix-tower/actions/workflows/pre-commit.yml?query=branch%3A18.0)
[![Build Status](https://github.com/cetmix/cetmix-tower/actions/workflows/test.yml/badge.svg?branch=18.0)](https://github.com/cetmix/cetmix-tower/actions/workflows/test.yml?query=branch%3A18.0)
[![codecov](https://codecov.io/gh/cetmix/cetmix-tower/branch/18.0/graph/badge.svg)](https://codecov.io/gh/cetmix/cetmix-tower)
<!-- /!\ Non OCA Context : Set here the badge of your translation instance. -->

<!-- /!\ do not modify above this line -->

Cetmix Tower

<!-- /!\ do not modify below this line -->

<!-- prettier-ignore-start -->

[//]: # (addons)

Available addons
----------------
addon | version | maintainers | summary
--- | --- | --- | ---
[cetmix_drone](cetmix_drone/) | 18.0.1.0.1 |  | Run long work on external workers and get the result back in Odoo
[cetmix_tower](cetmix_tower/) | 18.0.1.1.0 |  | Odoo SAAS Server Application Management
[cetmix_tower_aws](cetmix_tower_aws/) | 18.0.1.0.1 |  | Cetmix Tower AWS EC2 API integration
[cetmix_tower_backup](cetmix_tower_backup/) | 18.0.1.1.0 |  | Durable Jet backups and restore into new Jets
[cetmix_tower_backup_git](cetmix_tower_backup_git/) | 18.0.1.1.0 |  | Capture and restore Jet Git Projects with backups
[cetmix_tower_base](cetmix_tower_base/) | 18.0.2.0.0 |  | Core access groups, menus and mixins for Cetmix Tower
[cetmix_tower_drone_ssh](cetmix_tower_drone_ssh/) | 18.0.1.0.1 |  | Run Cetmix Tower SSH commands on external drones
[cetmix_tower_git](cetmix_tower_git/) | 18.0.4.1.0 |  | Cetmix Tower Git Management Tools
[cetmix_tower_git_github](cetmix_tower_git_github/) | 18.0.1.1.0 |  | List GitHub branches, pull requests, and commits on a Git remote
[cetmix_tower_monitoring](cetmix_tower_monitoring/) | 18.0.1.1.0 |  | Current server and jet metrics in Cetmix Tower
[cetmix_tower_ovh](cetmix_tower_ovh/) | 18.0.1.0.1 | <a href='https://github.com/GSLabIt'><img src='https://github.com/GSLabIt.png' width='32' height='32' style='border-radius:50%;' alt='GSLabIt'/></a> | Cetmix Tower OVH API integration
[cetmix_tower_server](cetmix_tower_server/) | 18.0.4.3.0 |  | Manage servers and applications from Odoo
[cetmix_tower_server_project_link](cetmix_tower_server_project_link/) | 18.0.1.0.0 |  | Link Cetmix Tower Jets to Odoo Project tasks
[cetmix_tower_server_queue](cetmix_tower_server_queue/) | 18.0.2.1.2 |  | Cetmix Tower asynchronous task execution using 'queue_job'
[cetmix_tower_ssh_proxy](cetmix_tower_ssh_proxy/) | 18.0.1.0.1 |  | Connect to Tower servers through SSH jump/proxy servers
[cetmix_tower_webhook](cetmix_tower_webhook/) | 18.0.2.2.0 |  | Webhook implementation for Cetmix Tower
[cetmix_tower_yaml](cetmix_tower_yaml/) | 18.0.4.1.0 |  | Cetmix Tower YAML export/import
[cx_web_refresh_from_backend](cx_web_refresh_from_backend/) | 18.0.1.0.0 |  | Refresh frontend views from backend
[cx_web_widget_autocomplete](cx_web_widget_autocomplete/) | 18.0.1.0.0 |  | Autocomplete widget

[//]: # (end addons)

<!-- prettier-ignore-end -->

## Licenses

This repository is licensed under [AGPL-3.0](LICENSE).

However, each module can have a totally different license, as long as they adhere to Cetmix
policy. Consult each module's `__manifest__.py` file, which contains a `license` key
that explains its license.

----
<!-- /!\ Non OCA Context : Set here the full description of your organization. -->
## Skills for AI agents

Create Jet Templates, Flight Plans, Commands and any other assets using AI: [https://github.com/cetmix/cetmix-tower-skills](https://github.com/cetmix/cetmix-tower-skills)
