# Your answers go in terraform.tfvars (example: terraform.tfvars.example). No secret belongs here:
# passwords and keys go straight to Parameter Store with put-secrets.sh.

variable "domain" {
  description = "Address of the site, without https://"
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9.-]+\\.[a-z]+$", var.domain))
    error_message = "Write only the domain, for example dueflow.duckdns.org."
  }
}

variable "alert_email" {
  description = "Where alarms and cost warnings go"
  type        = string
}

variable "region" {
  description = "AWS region; Mumbai is the closest to the users"
  type        = string
  default     = "ap-south-1"
}

variable "instance_type" {
  description = "An ARM (t4g) type: the release workflow builds ARM images"
  type        = string
  default     = "t4g.small"
  validation {
    condition     = startswith(var.instance_type, "t4g.")
    error_message = "Use a t4g type; the image is built for ARM."
  }
}

variable "monthly_budget_usd" {
  description = "A cost warning is mailed at 80% of this, and when the month is heading past it"
  type        = number
  default     = 15
}

variable "google_client_id" {
  description = "Google sign-in client ID (not a secret); empty turns Google sign-in off"
  type        = string
  default     = ""
}

variable "google_api_key" {
  description = "Google API key for choosing files from Drive (public by nature); empty turns it off"
  type        = string
  default     = ""
}

variable "zoho_client_id" {
  description = "Client ID from api-console.zoho.in (not a secret); empty turns Zoho Books off"
  type        = string
  default     = ""
}

variable "gmail_address" {
  description = "Gmail address the app sends from; empty turns email off"
  type        = string
  default     = ""
}

variable "ai_provider" {
  description = "anthropic, gemini, or empty for no AI"
  type        = string
  default     = ""
  validation {
    condition     = contains(["", "anthropic", "gemini"], var.ai_provider)
    error_message = "Use anthropic, gemini or leave it empty."
  }
}

variable "ai_model" {
  description = "Model name at that provider"
  type        = string
  default     = ""
}

variable "github_repository" {
  description = "owner/name, whose releases may be deployed"
  type        = string
  default     = "harshupanghal/dueflow"
}

variable "github_subject_prefix" {
  description = "How GitHub names the repository when it signs in to AWS, IDs included, so a new repository with the same name is not trusted: gh api repos/OWNER/NAME/actions/oidc/customization/sub"
  type        = string
  default     = "repo:harshupanghal@155952563/dueflow@1492147969"
}
