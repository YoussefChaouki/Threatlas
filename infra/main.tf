data "azurerm_client_config" "current" {}

locals {
  name = "mirador-${var.environment}"
  # Some names are unique across Azure: derive a stable suffix.
  suffix        = substr(sha1("${var.subscription_id}/${var.environment}"), 0, 6)
  database_name = "mirador"
  tags = {
    project     = "mirador"
    environment = var.environment
    managed_by  = "terraform"
  }
}

resource "azurerm_resource_group" "main" {
  name     = "rg-${local.name}"
  location = var.location
  tags     = local.tags
}

resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-${local.name}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  # Caps the bill if something logs in a loop. The first 5 GB a month are free.
  daily_quota_gb = 0.15
  tags           = local.tags
}

resource "azurerm_consumption_budget_subscription" "main" {
  name            = "budget-${local.name}"
  subscription_id = "/subscriptions/${var.subscription_id}"
  amount          = var.monthly_budget
  time_grain      = "Monthly"

  time_period {
    start_date = formatdate("YYYY-MM-01'T'00:00:00Z", plantimestamp())
  }

  dynamic "notification" {
    for_each = [50, 80, 100]
    content {
      operator       = "GreaterThanOrEqualTo"
      threshold      = notification.value
      contact_emails = var.budget_emails
    }
  }

  lifecycle {
    ignore_changes = [time_period]
  }
}
