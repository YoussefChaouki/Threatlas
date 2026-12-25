# Azure infrastructure

Terraform configuration for running Mirador on Azure. The reasons behind each
choice are in [ADR-0012](../docs/adr/0012-azure-production.md).

```
browser ──► interface (public, Microsoft sign-in) ──► API (private) ──┬─► PostgreSQL + pgvector
                                                                     └─► chat and embedding models
```

Merging never creates or changes infrastructure. Applying is a manual step.

## First deployment

You need the Azure CLI, Terraform 1.11 or later, and the Owner role on the
subscription. Creating an app registration must be allowed in the tenant.

1. **Publish the images.** The first merge on `main` does it. Then make the two
   packages (`mirador-ai-api`, `mirador-ai-web`) public in their GitHub settings,
   so that Azure can pull them.
2. **Prepare the subscription**, once:
   ```bash
   az login
   ./bootstrap.sh <subscription-id> <region>
   ```
   Then run the `terraform init` command it prints.
3. **Check the region.** Student subscriptions allow only a few regions, listed in
   the portal under Policy > Assignments > Allowed resource deployment regions.
   In an allowed region, check the database sizes and the model quota:
   ```bash
   az postgres flexible-server list-skus --location westus3 --output table
   az cognitiveservices usage list --location westus3 --output table
   ```
4. **Describe the deployment**: `cp terraform.tfvars.example terraform.tfvars` and fill it in.
5. **Review, then create.** This is when spending starts:
   ```bash
   terraform plan -out plan.tfplan
   terraform apply plan.tfplan
   ```
   A new role can take a few minutes to become effective. If a step is refused
   for that reason, plan and apply again.
6. **Connect GitHub.** Create an environment named `production`, require your
   approval and restrict it to `main`. Add the values of
   `terraform output github_variables` as repository variables, plus
   `AZURE_DEPLOY_ENABLED` set to `true`.
7. **Run the Deploy workflow** with the same `image_tag`. It creates the database
   schema and loads the threat patterns; the application is not usable before.

## Day to day

- **Deploy**: merge on `main`, wait for CI, approve the deployment.
- **Roll back**: run the Deploy workflow by hand with an earlier commit SHA.
  Migrations are not reverted, so they must stay compatible with the previous version.
- **Destroy**: `terraform destroy`, which also deletes the database and its reports.
  The storage account holding the state remains, for a few cents a month.

## Fallback: call OpenAI directly

If the Azure model is unavailable or not good enough, store an OpenAI key in the
vault, then switch. The key never goes through Terraform:

```bash
read -rs OPENAI_KEY
az keyvault secret set --vault-name "$(terraform output -raw key_vault_name)" \
  --name openai-api-key --value "$OPENAI_KEY" --output none
unset OPENAI_KEY
```

Then set `openai_direct = true` in `terraform.tfvars`, plan and apply. OpenAI bills
these calls to its own account: the Azure credit and budget do not cover them.

## Cost

PostgreSQL is billed around the clock and is the main fixed cost: roughly $26 a
month for the default size, storage excluded (East US 2 price seen in December 2026,
to confirm for your region). The older `B_Standard_B1ms` is cheaper; use it if your
region still lists it. Containers stop after 15 minutes without traffic, and models are
billed per token (`gpt-oss-120b`: $0.15 per million in, $0.60 out). The budget sends alerts at 50, 80 and 100 %, but does not stop anything.

## Checks

These need no Azure account and also run in CI:

```bash
terraform init -backend=false && terraform validate && terraform test
```
