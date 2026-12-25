resource "azurerm_cognitive_account" "foundry" {
  name                  = "ai-${local.name}-${local.suffix}"
  resource_group_name   = azurerm_resource_group.main.name
  location              = azurerm_resource_group.main.location
  kind                  = "AIServices"
  sku_name              = "S0"
  custom_subdomain_name = "ai-${local.name}-${local.suffix}"
  # No API key exists: only the identities below can call the models.
  local_auth_enabled = false
  tags               = local.tags

  # Models that are not Azure OpenAI's are deployed through Foundry projects.
  project_management_enabled = true
  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_cognitive_deployment" "chat" {
  count = var.openai_direct ? 0 : 1

  name                   = var.chat_model.name
  cognitive_account_id   = azurerm_cognitive_account.foundry.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = var.chat_model.format
    name    = var.chat_model.name
    version = var.chat_model.version
  }

  sku {
    name     = var.chat_model.sku
    capacity = var.chat_model.capacity
  }
}

resource "azurerm_cognitive_deployment" "embedding" {
  count = var.openai_direct ? 0 : 1

  name                   = var.embedding_model.name
  cognitive_account_id   = azurerm_cognitive_account.foundry.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.embedding_model.name
    version = var.embedding_model.version
  }

  sku {
    name     = var.embedding_model.sku
    capacity = var.embedding_model.capacity
  }

  # An account accepts one deployment change at a time.
  depends_on = [azurerm_cognitive_deployment.chat]
}

# "Cognitive Services OpenAI User" would cover OpenAI's own models only.
resource "azurerm_role_assignment" "models" {
  for_each = toset(["app", "setup"])

  scope                = azurerm_cognitive_account.foundry.id
  role_definition_name = "Cognitive Services User"
  principal_id         = azurerm_user_assigned_identity.main[each.key].principal_id
  principal_type       = "ServicePrincipal"
}
