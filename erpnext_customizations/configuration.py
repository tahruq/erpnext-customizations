"""Capture, compare, and package reviewed Frappe configuration."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from shutil import copy2, copytree
from tempfile import TemporaryDirectory

APP = Path(__file__).resolve().parent
MODULE = "ERPNext Customizations"
# Fixture files sort by filename in Frappe. Put dependencies before their consumers.
RECORD_TYPES = (
    "Module Def", "Role", "Role Profile", "Module Profile",
    "DocType", "Custom Field", "Property Setter", "Custom DocPerm",
    "Workflow State", "Workflow Action Master", "Workflow",
    "Print Format", "Letter Head", "Report", "Page", "Custom Role",
    "Workspace", "Workspace Sidebar", "Desktop Icon",
    "Client Script", "Server Script",
)
BASELINE_ONLY = {"Page"}
IGNORED = {
    "owner", "modified_by", "creation", "modified", "idx", "docstatus",
    "_assign", "_comments", "_liked_by", "_user_tags", "lft", "rgt",
}
CHILD_KEYS = {"name", "parent", "parenttype", "parentfield", "doctype"}


def clean(document, child=False):
    ignored = IGNORED | CHILD_KEYS if child else IGNORED
    return {
        field: [clean(row, child=True) if isinstance(row, dict) else row for row in value]
        if isinstance(value, list) else value
        for field, value in document.items()
        if field not in ignored
    }


def capture():
    """Bench entry point. Serialize customization metadata to stdout."""
    import frappe

    snapshot = {}
    for doctype in RECORD_TYPES:
        if not frappe.db.exists("DocType", doctype):
            continue
        filters = {"custom": 1} if doctype in ("DocType", "Module Def") else {}
        names = frappe.get_all(doctype, filters=filters, pluck="name", order_by="name")
        snapshot[doctype] = [
            clean(frappe.get_doc(doctype, name).as_dict(no_nulls=True, no_private_properties=True))
            for name in names
        ]
    return snapshot


def capture_site(site, sites_path):
    import frappe

    frappe.init(site=site, sites_path=sites_path)
    frappe.connect(set_admin_as_user=False)
    try:
        frappe.db.sql("START TRANSACTION READ ONLY")
        return capture()
    finally:
        frappe.db.rollback()
        frappe.destroy()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def index(snapshot):
    result = {}
    for doctype, documents in snapshot.items():
        if doctype not in RECORD_TYPES:
            raise ValueError(f"Unsupported configuration type: {doctype}")
        for document in documents:
            key = (doctype, document["name"])
            if key in result or doctype != document["doctype"]:
                raise ValueError(f"Invalid or duplicate document: {key}")
            result[key] = clean(document)
    return result


def difference(source, baseline):
    return {
        key: "added" if key not in baseline else "changed"
        for key, document in source.items()
        if baseline.get(key) != document
    }


def package(source, baseline, selection, destination):
    changes = difference(source, baseline)
    selected = {(entry["doctype"], entry["name"]) for entry in selection}
    if not selected:
        raise ValueError("Review and select at least one customization")
    if destination.exists():
        raise FileExistsError(destination)

    fixtures = defaultdict(list)
    permissions = defaultdict(list)
    doctypes = {}
    for key in sorted(selected):
        doctype, name = key
        if key not in changes or doctype in BASELINE_ONLY:
            raise ValueError(f"Selection requires a changed supported record: {key}")
        document = source[key]
        if doctype == "DocType":
            if not document.get("custom"):
                raise ValueError(f"Use Custom Fields and Property Setters for standard DocType {name}")
            slug = name.lower().replace(" ", "_").replace("-", "_")
            if not slug.isidentifier() or slug in doctypes:
                raise ValueError(f"Invalid or duplicate DocType module path: {name}")
            doctypes[slug] = {
                **document,
                "custom": 0,
                "module": MODULE,
                "field_order": [field["fieldname"] for field in document["fields"]],
            }
        elif doctype == "Custom DocPerm":
            permissions[document["parent"]].append(document)
        else:
            fixtures[doctype].append(document)

    with TemporaryDirectory(dir=destination.parent) as work:
        root = Path(work) / "app"
        output = root / APP.name
        copytree(
            APP, output,
            ignore=lambda _, names: {"__pycache__", "doctype", "custom", "fixtures", "package_manifest.json"} & set(names),
        )
        for name in (".gitignore", "README.md", "builds.json", "pyproject.toml"):
            copy2(APP.parent / name, root / name)
        schema_root = output / APP.name / "doctype"
        for slug, document in doctypes.items():
            dump(schema_root / slug / (slug + ".json"), document)
            for folder in (schema_root, schema_root / slug):
                (folder / "__init__.py").touch()
            controller = "".join(part.title() for part in slug.split("_"))
            (schema_root / slug / (slug + ".py")).write_text(
                "from frappe.model.document import Document\n\n\n"
                f"class {controller}(Document):\n    pass\n", encoding="utf-8"
            )
        for order, doctype in enumerate(RECORD_TYPES, start=1):
            if doctype in fixtures:
                dump(output / "fixtures" / f"{order:02d}_{doctype.lower().replace(' ', '_')}.json", fixtures[doctype])
        for parent, records in permissions.items():
            expected = {key for key, doc in source.items() if key[0] == "Custom DocPerm" and doc["parent"] == parent}
            if not expected <= selected:
                raise ValueError(f"Select the complete permission set for {parent}")
            slug = parent.lower().replace(" ", "_").replace("-", "_")
            if not slug.isidentifier():
                raise ValueError(f"Invalid permission module path: {parent}")
            dump(
                output / APP.name / "custom" / (slug + ".json"),
                {
                    "doctype": parent,
                    "sync_on_migrate": 1,
                    "custom_fields": [],
                    "property_setters": [],
                    "custom_perms": records,
                },
            )
        dump(output / "package_manifest.json", {"records": sorted([list(key) for key in selected])})
        root.rename(destination)


def check_install():
    import frappe

    manifest = APP / "package_manifest.json"
    if not manifest.is_file() or not (records := load(manifest).get("records")):
        frappe.throw("Generate the reviewed ERPNext customization package before installing.")
    elif any(doctype == "Server Script" for doctype, _ in records) and not frappe.conf.get("server_script_enabled"):
        frappe.throw("Enable Frappe Server Scripts on the target Bench before installing ERPNext Customizations.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("production", nargs="?")
    parser.add_argument("baseline", nargs="?")
    parser.add_argument("--capture-site")
    parser.add_argument("--sites-path")
    parser.add_argument("--selection")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.capture_site:
        if not args.sites_path or args.production or args.baseline or args.selection or args.output:
            parser.error("--capture-site requires --sites-path and takes no comparison arguments")
        print(json.dumps(capture_site(args.capture_site, args.sites_path), default=str))
        return
    if not args.production or not args.baseline or args.sites_path:
        parser.error("provide both the production and baseline snapshots")
    if bool(args.selection) != bool(args.output):
        parser.error("--selection and --output must be used together")
    source, baseline = [index(load(path)) for path in (args.production, args.baseline)]
    if args.selection:
        package(source, baseline, load(args.selection), args.output.resolve())
    else:
        for (doctype, name), status in sorted(difference(source, baseline).items()):
            print(f"{status}\t{doctype}\t{name}")
        for doctype, name in sorted(baseline.keys() - source.keys()):
            print(f"baseline only\t{doctype}\t{name}")


if __name__ == "__main__":
    main()

