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
}

resource "azurerm_cognitive_deployment" "chat" {
  name                   = var.chat_model.name
  cognitive_account_id   = azurerm_cognitive_account.foundry.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.chat_model.name
    version = var.chat_model.version
  }

  sku {
    name     = var.chat_model.sku
    capacity = var.chat_model.capacity
  }
}

resource "azurerm_cognitive_deployment" "embedding" {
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

resource "azurerm_role_assignment" "models" {
  for_each = toset(["app", "setup"])

  scope                = azurerm_cognitive_account.foundry.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = azurerm_user_assigned_identity.main[each.key].principal_id
  principal_type       = "ServicePrincipal"
}
