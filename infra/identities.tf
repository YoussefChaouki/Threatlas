# One identity per role, so that each holds only the rights it uses.
#   app     the API: calls the models, reads and writes reports
#   web     the interface: reads the sign-in secret
#   setup   the migration job: owns the database schema
#   deploy  GitHub Actions: changes image versions
resource "azurerm_user_assigned_identity" "main" {
  for_each = toset(["app", "web", "setup", "deploy"])

  name                = "id-${local.name}-${each.key}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

# GitHub proves which job is running with a signed token: no Azure password is
# stored on GitHub. The "production" environment requires a manual approval.
resource "azurerm_federated_identity_credential" "github" {
  name                      = "github-production"
  user_assigned_identity_id = azurerm_user_assigned_identity.main["deploy"].id
  issuer                    = "https://token.actions.githubusercontent.com"
  audience                  = ["api://AzureADTokenExchange"]
  subject                   = var.github_oidc_subject
}

resource "azurerm_role_assignment" "deploy" {
  for_each = toset(["Container Apps Contributor", "Container Apps Jobs Contributor"])

  scope                = azurerm_resource_group.main.id
  role_definition_name = each.key
  principal_id         = azurerm_user_assigned_identity.main["deploy"].principal_id
  principal_type       = "ServicePrincipal"
}

# Updating an app re-attaches its identity, which needs this right on it.
resource "azurerm_role_assignment" "deploy_attach_identity" {
  for_each = toset(["app", "web", "setup"])

  scope                = azurerm_user_assigned_identity.main[each.key].id
  role_definition_name = "Managed Identity Operator"
  principal_id         = azurerm_user_assigned_identity.main["deploy"].principal_id
  principal_type       = "ServicePrincipal"
}
