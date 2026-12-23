## 18.0.4.2.0 (2026-12-23)

- Features: Head suggestions on the jet form use the jet's own secret value for the repository API token. A Git project with a single jet uses that jet's value too. (5727)


## 18.0.4.0.1 (2026-11-10)

- Bugfixes: The Jet Create and Clone wizards list branches, pull requests, and commits for Head. (5719) (5719)


## 18.0.4.0.0 (2026-11-09)

- Features: Pass the selected environment from the Create Jet and Clone Jet wizards with Git Projects to the new jet. (5708)


## 18.0.3.2.0 (2026-11-04)

- Features: Autocomplete Git remote Head, and keep a slash inside a branch name. (5696)


## 18.0.3.1.0 (2026-10-29)

- Features: Git records follow the flat YAML file layout. (5653)

- Bugfixes: Creating a server from a YAML file copies its files onto the new server instead of taking them from the existing one. (5653)


## 18.0.3.0.1 (2026-10-15)

- Features: Show Git Projects on a Jet only when its template enables them. (5687)


## 18.0.3.0.0 (2026-09-17)

- Features: Link Git Projects to Jets, edit remotes as a flat list, and write them to the
  host with the Upload Git Project command.

  Server-based Git Project links remain available for servers that do not use
  Jets. (5201)


## 18.0.1.0.2 (2026-03-10)

- Features: Provide git project name using the `__git_project__` custom value when creating a project in flight plan. Improve the UI and UX of Git Projects. (5197)

- Bugfixes: Link server to git project only once. (5214)


## 18.0.1.0.1 (2025-12-17)

- Features: Improve search views, implement the search panel for selected views. (5139)
