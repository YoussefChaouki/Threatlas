# Microsoft sign-in in front of the interface. Being in the tenant is not
# enough: only the people assigned below get through.
locals {
  web_name = "ca-${local.name}-web"
  web_url  = "https://${local.web_name}.${azurerm_container_app_environment.main.default_domain}"
}

resource "azuread_application" "web" {
  display_name     = "Mirador (${var.environment})"
  sign_in_audience = "AzureADMyOrg"
  owners           = [data.azurerm_client_config.current.object_id]

  web {
    redirect_uris = ["${local.web_url}/.auth/login/aad/callback"]
    implicit_grant {
      id_token_issuance_enabled = true
    }
  }
}

resource "azuread_service_principal" "web" {
  client_id                    = azuread_application.web.client_id
  app_role_assignment_required = true
  owners                       = [data.azurerm_client_config.current.object_id]
}

resource "azuread_app_role_assignment" "users" {
  for_each = setunion(var.allowed_user_object_ids, [data.azurerm_client_config.current.object_id])

  # All zeros is the default role of an application that defines none.
  app_role_id         = "00000000-0000-0000-0000-000000000000"
  principal_object_id = each.key
  resource_object_id  = azuread_service_principal.web.object_id
}

resource "azuread_application_password" "web" {
  application_id = azuread_application.web.id
  display_name   = "container-apps-sign-in"
}

resource "azurerm_key_vault" "main" {
  name                       = "kv-${local.name}-${local.suffix}"
  resource_group_name        = azurerm_resource_group.main.name
  location                   = azurerm_resource_group.main.location
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true
  soft_delete_retention_days = 7
  # The environment is destroyed between sessions, so its name must be reusable.
  purge_protection_enabled = false
  tags                     = local.tags
}

# Written through Azure's management API: the vault's own API would refuse
# until a role granted in this same run has propagated.
resource "azapi_resource" "signin_secret" {
  type      = "Microsoft.KeyVault/vaults/secrets@2024-11-01"
  name      = "web-signin-secret"
  parent_id = azurerm_key_vault.main.id

  sensitive_body = {
    properties = { value = azuread_application_password.web.value }
  }
}

resource "azurerm_role_assignment" "web_secret" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.main["web"].principal_id
  principal_type       = "ServicePrincipal"
}

# Lets whoever applies this configuration store the OpenAI key by hand, so that
# it never goes through Terraform or its state.
resource "azurerm_role_assignment" "vault_owner" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

locals {
  openai_key_url = "${azurerm_key_vault.main.vault_uri}secrets/openai-api-key"
}

# Limited to this secret: the backend cannot read the sign-in one.
resource "azurerm_role_assignment" "openai_key" {
  for_each = var.openai_direct ? toset(["app", "setup"]) : toset([])

  scope                = "${azurerm_key_vault.main.id}/secrets/openai-api-key"
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.main[each.key].principal_id
  principal_type       = "ServicePrincipal"
}

resource "azapi_resource" "web_auth" {
  type      = "Microsoft.App/containerApps/authConfigs@2025-07-01"
  name      = "current"
  parent_id = azurerm_container_app.web.id

  body = {
    properties = {
      platform = { enabled = true }
      globalValidation = {
        unauthenticatedClientAction = "RedirectToLoginPage"
        redirectToProvider          = "azureactivedirectory"
      }
      identityProviders = {
        azureActiveDirectory = {
          enabled = true
          registration = {
            clientId                = azuread_application.web.client_id
            clientSecretSettingName = "signin-secret"
            openIdIssuer            = "https://login.microsoftonline.com/${data.azurerm_client_config.current.tenant_id}/v2.0"
          }
        }
      }
    }
  }
}
