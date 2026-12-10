app_name = "erpnext_customizations"
app_title = "ERPNext Customizations"
app_publisher = "tahruq"
app_description = "Site-specific ERPNext configuration"

required_apps = ["erpnext", "hrms", "payments", "posawesome", "supplier_invoice_types"]
before_install = "erpnext_customizations.configuration.check_install"

