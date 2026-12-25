output "web_url" {
  description = "Public address of the interface."
  value       = local.web_url
}

output "key_vault_name" {
  description = "Vault that receives the OpenAI key when openai_direct is used."
  value       = azurerm_key_vault.main.name
}

output "github_variables" {
  description = "Variables to set on GitHub. None is a secret."
  value = {
    AZURE_CLIENT_ID       = azurerm_user_assigned_identity.main["deploy"].client_id
    AZURE_TENANT_ID       = data.azurerm_client_config.current.tenant_id
    AZURE_SUBSCRIPTION_ID = var.subscription_id
    AZURE_RESOURCE_GROUP  = azurerm_resource_group.main.name
    AZURE_NAME            = local.name
  }
}
