# ERPNext Customizations

This repository contains the Frappe app and packaging tool. It currently has no approved production fixtures. The install hook blocks a package with no approved records.

## Capture and review

Use the pinned app versions from `builds.json`. Use the POS Awesome fork commit listed there for the clean reference build. Its CU Reference fields and frontend changes already ship in POS Awesome.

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

Start with Petty Cash Entry, Petty Cash Entry Item, Expense Invoice, and the intended Desk workspaces. Check shared standard reports and pages for code changes. Custom Desk Pages require manual handling in app source. Validate role and workspace visibility, account mappings, print assets, and the exact behavior and enablement of the scripts. Choose one owner for each CU Reference field and check production-specific edits before deciding whether to include them.

## Installation

After a reviewed bundle has been generated, add that source to the target Bench and install `erpnext_customizations` on a disposable site with its required apps installed. Runtime installation and permissions still need verification on a fresh site. Server Script fixtures require the site or bench to support Server Scripts.

