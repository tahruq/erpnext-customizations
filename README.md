# ERPNext Customizations

This Frappe v16 app packages configuration extracted from the production ERPNext site using a read-only database transaction. The captured metadata was reviewed against tracked JSON from the six deployed apps. The reference check used app source and fixtures. A newly provisioned Bench comparison and live installation are pending.

## Included configuration

- Expense Invoice, Petty Cash Entry, and Petty Cash Entry Item, including their schema and permissions.
- Seven custom modules, ten role definitions, two report permission records, and 820 custom permission rows across 109 DocTypes. Each listed DocType has its complete production override set.
- Eight custom fields and 184 property setters. The Sales Invoice CU Reference fixture preserves the site-specific field options over the POS fork's base definition.
- Seven site-created workspaces, four workspace overlays, two sidebars, and fifteen Desk icons. The old Sales User - Invoice Only icon points at a missing sidebar on the source site. The Sales User workspace and its role remain included.
- Z REPORT, Petty Cash Entry Voucher, three client scripts, and eleven document-event server scripts.

The bundle contains configuration and application source. User assignments, transaction records, raw exports, and attachments are outside the package. Recreate production-specific company, warehouse, and account references in the destination setup or adapt the corresponding defaults and scripts. Review any print template or Desk configuration that points to site files before using it on another site.

## Installation

Use the pinned app revisions from `builds.json`. Install the required apps and complete the ERPNext setup on an isolated site first. Use POS Awesome fork commit `4513186` for its committed CU Reference frontend and schema changes. The install hook requires Server Scripts to be enabled on the target Bench because the package contains active business rules. The app re-applies the packaged custom permission sets during migration, so use it on a fresh site or a site whose permission configuration it is meant to manage.

After the dependencies have been installed and configured, add this repository to the target Bench and install `erpnext_customizations` with Bench. Validate workspace routes and role access, purchase and sales CU validation, and the Petty Cash save, submit, cancel, and print flow before deployment.

## Recapture and review

Run the capture with the Bench's Python environment and keep the output in a private working directory. The app source may be outside the Bench. Capture reads customization metadata and performs no app installation. Run the same command against a clean reference Bench when available.

```sh
PYTHONPATH=/path/to/repository /path/to/bench/env/bin/python \
  -m erpnext_customizations.configuration --capture-site SITE \
  --sites-path /path/to/bench/sites > /private/path/snapshot.json
```

Review snapshots in private storage. They can include script code, account names, role definitions, and references to production assets. Keep raw snapshots and transaction data out of Git.

```sh
python -m erpnext_customizations.configuration .private/production.json .private/baseline.json
python -m erpnext_customizations.configuration .private/production.json .private/baseline.json \
  --selection .private/selection.json --output ../reviewed-app
```

The selection is a JSON array of objects with `doctype` and `name` keys. Review additions and edits together with their linked records before approving them. Baseline-only entries are reported for review. The generated app never deletes them.

Custom Desk Pages require manual handling in app source. When selecting custom permissions, include every row for each selected DocType. The generator rejects partial sets because Frappe replaces the corresponding custom permission table on migration.

