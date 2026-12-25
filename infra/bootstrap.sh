#!/usr/bin/env bash
# Prepare a subscription for Terraform, once: enable the Azure services used
# and create the storage account that keeps Terraform's state. Safe to re-run.
#
#   az login
#   ./bootstrap.sh <subscription-id> [region]
set -euo pipefail

subscription="${1:?usage: ./bootstrap.sh <subscription-id> [region]}"
location="${2:-eastus2}"
group="rg-mirador-tfstate"
account="stmiradortf$(printf '%s' "$subscription" | shasum | cut -c1-8)"

az account set --subscription "$subscription"

for provider in Microsoft.App Microsoft.CognitiveServices Microsoft.Consumption \
  Microsoft.DBforPostgreSQL Microsoft.KeyVault Microsoft.ManagedIdentity \
  Microsoft.OperationalInsights Microsoft.Storage; do
  az provider register --namespace "$provider" --wait
done

az group create --name "$group" --location "$location" --output none
# The state holds the sign-in secret: no public files, no account keys.
az storage account create --name "$account" --resource-group "$group" \
  --location "$location" --sku Standard_LRS --min-tls-version TLS1_2 \
  --allow-blob-public-access false --allow-shared-key-access false --output none
az storage account blob-service-properties update --account-name "$account" \
  --resource-group "$group" --enable-versioning true --output none
az storage container-rm create --name tfstate --storage-account "$account" \
  --resource-group "$group" --output none
az role assignment create --role "Storage Blob Data Contributor" \
  --assignee-object-id "$(az ad signed-in-user show --query id --output tsv)" \
  --assignee-principal-type User \
  --scope "$(az storage account show --name "$account" --resource-group "$group" --query id --output tsv)" \
  --output none

cat <<EOF
Ready. Access to the state can take a few minutes to become effective. Then:

  terraform init -backend-config=storage_account_name=$account -backend-config=key=mirador-prod.tfstate
EOF
