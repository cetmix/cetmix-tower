## 18.0.4.1.0 (2026-12-21)

- Bugfixes: Allow exports with empty restricted backup fields; require Root when those
  fields contain data. Imports retain normal field and record permissions and
  report required Root membership for restricted fields, even when empty.
  Limit privileged empty-field probes to the current record and requested field
  so other restricted values do not enter the shared transaction cache. (5711)


## 18.0.4.0.0 (2026-11-09)

- Features: Export and import variable value environments and the Jet Template Default Environment as environment references, and the Jet Template Requires Environment flag as a boolean. (5708)


## 18.0.3.1.0 (2026-10-29)

- Features: YAML files list each record on its own, dependencies first, so import can tell the records you selected from the records they use. (5653)


## 18.0.2.0.0 (2026-04-07)

- Features: Jets! (4700)
