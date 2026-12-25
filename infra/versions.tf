terraform {
  required_version = ">= 1.11"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.16"
    }
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 3.10"
    }
    azapi = {
      source  = "Azure/azapi"
      version = "~> 2.14"
    }
  }

  # Storage account created by bootstrap.sh, passed with -backend-config.
  backend "azurerm" {
    container_name   = "tfstate"
    use_azuread_auth = true
  }
}

provider "azurerm" {
  subscription_id = var.subscription_id
  features {}
  # bootstrap.sh registers the few that are needed.
  resource_provider_registrations = "none"
}

provider "azapi" {
  subscription_id = var.subscription_id
}
