locals {
  api_image = "${var.image_repository}-api:${var.image_tag}"
  web_image = "${var.image_repository}-web:${var.image_tag}"

  # Settings shared by the API and the setup job, which run the same image.
  backend_env = merge(
    {
      EMBEDDING_MODEL = var.embedding_model.name
      REDIS_URL       = ""
    },
    var.openai_direct ? {
      LLM_MODEL            = var.openai_direct_model.name
      LLM_REASONING_EFFORT = var.openai_direct_model.reasoning_effort
      } : {
      LLM_MODEL            = var.chat_model.name
      LLM_REASONING_EFFORT = var.chat_reasoning_effort
      OPENAI_BASE_URL      = "https://${azurerm_cognitive_account.foundry.custom_subdomain_name}.openai.azure.com/openai/v1/"
    },
  )
  identity_env = {
    for role in ["app", "setup"] : role => {
      AZURE_MANAGED_IDENTITY_CLIENT_ID = azurerm_user_assigned_identity.main[role].client_id
      POSTGRES_DSN                     = "postgresql+asyncpg://${azurerm_user_assigned_identity.main[role].name}@${azurerm_postgresql_flexible_server.main.fqdn}:5432/${local.database_name}"
    }
  }
}

resource "azurerm_container_app_environment" "main" {
  name                       = "cae-${local.name}"
  resource_group_name        = azurerm_resource_group.main.name
  location                   = azurerm_resource_group.main.location
  logs_destination           = "log-analytics"
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
  tags                       = local.tags

  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
}

resource "azurerm_container_app" "api" {
  name                         = "ca-${local.name}-api"
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  workload_profile_name        = "Consumption"
  revision_mode                = "Single"
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.main["app"].id]
  }

  dynamic "secret" {
    for_each = var.openai_direct ? [local.openai_key_url] : []
    content {
      name                = "openai-api-key"
      identity            = azurerm_user_assigned_identity.main["app"].id
      key_vault_secret_id = secret.value
    }
  }

  # Private: only the interface, in the same environment, can reach it.
  ingress {
    external_enabled = false
    target_port      = 8000
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0
    max_replicas = 1
    # Azure counts request arrivals, not open requests, so an analysis that has
    # been streaming for minutes looks idle. Wait well past its duration: the first one took 16 minutes.
    cooldown_period_in_seconds = 1800

    container {
      name   = "api"
      image  = local.api_image
      cpu    = 1
      memory = "2Gi"

      dynamic "env" {
        for_each = merge(local.backend_env, local.identity_env["app"])
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "env" {
        for_each = var.openai_direct ? ["openai-api-key"] : []
        content {
          name        = "OPENAI_API_KEY"
          secret_name = env.value
        }
      }

      readiness_probe {
        transport = "HTTP"
        path      = "/health"
        port      = 8000
        timeout   = 5
      }
    }
  }

  lifecycle {
    # GitHub Actions owns the image version after the first deployment.
    ignore_changes = [template[0].container[0].image]
  }

  depends_on = [
    azurerm_cognitive_deployment.embedding,
    azurerm_role_assignment.models,
    azurerm_role_assignment.openai_key,
  ]
}

resource "azurerm_container_app" "web" {
  name                         = local.web_name
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  workload_profile_name        = "Consumption"
  revision_mode                = "Single"
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.main["web"].id]
  }

  secret {
    name                = "signin-secret"
    identity            = azurerm_user_assigned_identity.main["web"].id
    key_vault_secret_id = "${azurerm_key_vault.main.vault_uri}secrets/${azapi_resource.signin_secret.name}"
  }

  ingress {
    external_enabled = true
    target_port      = 3000
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas               = 0
    max_replicas               = 1
    cooldown_period_in_seconds = 1800

    container {
      name   = "web"
      image  = local.web_image
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name  = "MIRADOR_API_URL"
        value = "https://${azurerm_container_app.api.ingress[0].fqdn}"
      }

      readiness_probe {
        transport = "HTTP"
        path      = "/healthz"
        port      = 3000
      }
    }
  }

  lifecycle {
    ignore_changes = [template[0].container[0].image]
  }

  depends_on = [azurerm_role_assignment.web_secret]
}

# Applies the migrations, gives the API its database rights and loads the
# threat patterns. Started by each deployment, before the new version.
resource "azurerm_container_app_job" "setup" {
  name                         = "caj-${local.name}-setup"
  resource_group_name          = azurerm_resource_group.main.name
  location                     = azurerm_resource_group.main.location
  container_app_environment_id = azurerm_container_app_environment.main.id
  workload_profile_name        = "Consumption"
  replica_timeout_in_seconds   = 900
  replica_retry_limit          = 1
  tags                         = local.tags

  manual_trigger_config {}

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.main["setup"].id]
  }

  dynamic "secret" {
    for_each = var.openai_direct ? [local.openai_key_url] : []
    content {
      name                = "openai-api-key"
      identity            = azurerm_user_assigned_identity.main["setup"].id
      key_vault_secret_id = secret.value
    }
  }

  template {
    container {
      name    = "setup"
      image   = local.api_image
      cpu     = 0.5
      memory  = "1Gi"
      command = ["/bin/sh", "-c"]
      args    = ["python scripts/migrate.py && python scripts/ingest_patterns.py"]

      dynamic "env" {
        for_each = merge(local.backend_env, local.identity_env["setup"], {
          DB_APP_ROLE = azurerm_user_assigned_identity.main["app"].name
        })
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "env" {
        for_each = var.openai_direct ? ["openai-api-key"] : []
        content {
          name        = "OPENAI_API_KEY"
          secret_name = env.value
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [template[0].container[0].image]
  }

  depends_on = [
    azurerm_postgresql_flexible_server_active_directory_administrator.setup,
    azurerm_postgresql_flexible_server_configuration.extensions,
    azurerm_postgresql_flexible_server_database.main,
    azurerm_postgresql_flexible_server_firewall_rule.azure,
    azurerm_cognitive_deployment.embedding,
    azurerm_role_assignment.models,
    azurerm_role_assignment.openai_key,
  ]
}
