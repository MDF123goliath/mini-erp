"""Modèles dont les changements sont journalisés (« application.Modèle »).

Pour auditer un nouveau modèle, ajoutez-le ici et ajoutez son libellé dans
frontend/src/features/settings/auditLabels.js.
"""
AUDITED_MODELS = [
    # Utilisateurs et droits
    "authentication.User",
    "authentication.Role",
    "authentication.RoleModulePermission",
    # Articles
    "inventory.Category",
    "inventory.Supplier",
    "inventory.Article",
    "inventory.ArticleSupplier",
    "inventory.Delivery",
    "inventory.PurchaseOrder",
    # Ventes
    "sales.Customer",
    "sales.PaymentMethod",
    "sales.Sale",
    "sales.Invoice",
    "sales.Payment",
    # Personnel
    "hr.Employee",
    "hr.Sanction",
    "hr.LeaveRequest",
    "hr.AnnualBonus",
    # Configuration
    "settings_app.WorkSchedule",
    "settings_app.CompanyHoliday",
    "settings_app.BonusRule",
    "settings_app.CompanyProfile",
]

# Jamais copiés dans le journal (secrets) ou sans intérêt (horodatages techniques).
EXCLUDED_FIELDS = {"id", "password", "last_login", "created_at", "updated_at"}
