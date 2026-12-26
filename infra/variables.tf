variable "subscription_id" {
  description = "Azure subscription that receives and pays for the resources."
  type        = string
}

variable "environment" {
  description = "Deployment name, used in every resource name."
  type        = string
  default     = "prod"

  validation {
    condition     = can(regex("^[a-z0-9]{2,6}$", var.environment))
    error_message = "Use 2 to 6 lowercase letters or digits."
  }
}

variable "location" {
  description = "Azure region. It must offer the models and the database size below, and be allowed by the subscription's policies."
  type        = string
  default     = "westus3"
}

variable "chat_model" {
  description = "Model used by the agents. Capacity is in thousands of tokens per minute. Models other than OpenAI's have their own format, such as OpenAI-OSS."
  type = object({
    name     = string
    format   = optional(string, "OpenAI")
    version  = string
    sku      = optional(string, "GlobalStandard")
    capacity = optional(number, 50)
  })
  default = {
    name     = "gpt-oss-120b"
    format   = "OpenAI-OSS"
    version  = "1"
    capacity = 250
  }
}

variable "chat_reasoning_effort" {
  description = "Reasoning effort sent to the chat model; empty for models that have none. gpt-oss accepts low, medium or high."
  type        = string
  default     = "low"
}

variable "openai_direct" {
  description = "Fallback: call OpenAI directly instead of Azure models. The key must first be stored in Key Vault as openai-api-key."
  type        = bool
  default     = false
}

variable "openai_direct_model" {
  description = "Model used with openai_direct, and its reasoning effort."
  type = object({
    name             = string
    reasoning_effort = string
  })
  default = {
    name             = "gpt-6-luna"
    reasoning_effort = "none"
  }
}

variable "embedding_model" {
  description = "Embedding model. It must return 1536 dimensions, the size of the database column."
  type = object({
    name     = string
    version  = string
    sku      = optional(string, "GlobalStandard")
    capacity = optional(number, 50)
  })
  default = {
    name    = "text-embedding-3-small"
    version = "1"
  }
}

variable "database_sku" {
  description = "PostgreSQL size, as tier_name. Regions differ: West US 3 documents only the v2 burstable sizes."
  type        = string
  default     = "B_Standard_B2ats_v2"
}

variable "allowed_user_object_ids" {
  description = "Entra object IDs of the only people who can sign in, besides whoever applies this configuration."
  type        = set(string)
  default     = []
}

variable "budget_emails" {
  description = "Addresses that receive the budget alerts."
  type        = list(string)

  validation {
    condition     = length(var.budget_emails) > 0
    error_message = "Give at least one address: the alerts are the spending guard rail."
  }
}

variable "monthly_budget" {
  description = "Monthly budget, in the subscription's currency. Alerts go out at 50, 80 and 100 %; nothing is cut off."
  type        = number
  default     = 20
}

variable "image_tag" {
  description = "Image version for the first deployment (a commit SHA). Later versions are deployed by GitHub Actions."
  type        = string
}

variable "image_repository" {
  description = "Public registry path of the images, without the -api or -web suffix."
  type        = string
  default     = "ghcr.io/youssefchaouki/mirador-ai"
}

variable "github_oidc_subject" {
  description = "GitHub Actions job allowed to deploy: the production environment of this repository, identified by the immutable IDs GitHub uses for renamed repositories."
  type        = string
  default     = "repo:YoussefChaouki@145848186/mirador-ai@1227309847:environment:production"
}
