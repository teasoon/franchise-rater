#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Franchise Rater — one-shot Azure infrastructure.
#
# Creates, in a single resource group:
#   • Linux App Service (Python) for the FastAPI backend, with a system-assigned
#     managed identity and Key Vault references for secrets
#   • Static Web App for the React frontend (Free tier)
#   • Key Vault (RBAC) holding TMDB_TOKEN and ANTHROPIC_API_KEY
#   • Cosmos DB serverless account + database/container for verdict caching
#
# Usage (Azure Cloud Shell, WSL, or Git Bash):
#   export TMDB_TOKEN='eyJ...'
#   export ANTHROPIC_API_KEY='sk-ant-...'
#   bash infra/deploy.sh
#
# Re-running is safe: names are stable for a given subscription unless you
# override the variables. Secrets are re-written from the current env values.
# This script never prints secret values.
# ---------------------------------------------------------------------------
set -euo pipefail

RG="${RG:-franchise-rater-rg}"
LOCATION="${LOCATION:-eastus2}"
PREFIX="${PREFIX:-fr}"

command -v az >/dev/null || { echo "Azure CLI (az) is required."; exit 1; }
az account show >/dev/null || { echo "Run 'az login' first."; exit 1; }
: "${TMDB_TOKEN:?Set TMDB_TOKEN in your shell (never commit it)}"
: "${ANTHROPIC_API_KEY:?Set ANTHROPIC_API_KEY in your shell (never commit it)}"

# Non-interactive: auto-install any CLI extension a command needs.
az config set extension.use_dynamic_install=yes_without_prompt --only-show-errors -o none
az extension add --name staticwebapp --only-show-errors -o none 2>/dev/null || true

SUBSCRIPTION_SUFFIX="$(az account show --query id -o tsv | tr -d '-' | cut -c1-6)"
SUFFIX="${SUFFIX:-$SUBSCRIPTION_SUFFIX}"

APP_NAME="${APP_NAME:-${PREFIX}-api-${SUFFIX}}"
SWA_NAME="${SWA_NAME:-${PREFIX}-web-${SUFFIX}}"
KV_NAME="${KV_NAME:-${PREFIX}-kv-${SUFFIX}}"
COSMOS_NAME="${COSMOS_NAME:-${PREFIX}-cosmos-${SUFFIX}}"
PLAN_NAME="${PLAN_NAME:-${PREFIX}-plan}"
PYTHON_VERSION="${PYTHON_VERSION:-3.13}"
ANTHROPIC_MODEL="${ANTHROPIC_MODEL:-claude-sonnet-5-5}"
COSMOS_DB="${COSMOS_DB:-franchise_rater}"
COSMOS_CONTAINER="${COSMOS_CONTAINER:-verdicts}"

log() { printf '\n\033[1;33m==> %s\033[0m\n' "$*"; }

# --------------------------------------------------------------- resource group
log "Resource group: $RG ($LOCATION)"
az group create --name "$RG" --location "$LOCATION" --only-show-errors -o none

# ------------------------------------------------------------------- app service
log "App Service plan: $PLAN_NAME (Linux, B1)"
az appservice plan create \
  --name "$PLAN_NAME" --resource-group "$RG" --location "$LOCATION" \
  --is-linux --sku B1 --only-show-errors -o none

log "Web app: $APP_NAME (Python $PYTHON_VERSION)"
if az webapp show --name "$APP_NAME" --resource-group "$RG" -o none 2>/dev/null; then
  echo "  already exists"
else
  az webapp create \
    --name "$APP_NAME" --resource-group "$RG" --plan "$PLAN_NAME" \
    --runtime "PYTHON:$PYTHON_VERSION" --only-show-errors -o none
fi

az webapp update --name "$APP_NAME" --resource-group "$RG" \
  --https-only true --min-tls-version 1.2 --only-show-errors -o none

log "System-assigned managed identity"
PRINCIPAL_ID="$(az webapp identity assign \
  --name "$APP_NAME" --resource-group "$RG" \
  --query principalId -o tsv --only-show-errors)"
echo "  principalId: $PRINCIPAL_ID"

# --------------------------------------------------------------------- key vault
log "Key Vault: $KV_NAME (RBAC authorization)"
if az keyvault show --name "$KV_NAME" --resource-group "$RG" -o none 2>/dev/null; then
  echo "  already exists"
else
  az keyvault create \
    --name "$KV_NAME" --resource-group "$RG" --location "$LOCATION" \
    --enable-rbac-authorization true --only-show-errors -o none
fi

KV_ID="$(az keyvault show --name "$KV_NAME" --resource-group "$RG" --query id -o tsv)"
KV_URI="https://${KV_NAME}.vault.azure.net"

# The person running this script needs data-plane write access to load secrets.
SIGNED_IN_USER_ID="$(az ad signed-in-user show --query id -o tsv 2>/dev/null || true)"
if [[ -n "${SIGNED_IN_USER_ID}" ]]; then
  az role assignment create \
    --assignee "$SIGNED_IN_USER_ID" --role "Key Vault Secrets Officer" \
    --scope "$KV_ID" --only-show-errors -o none 2>/dev/null || true
  echo "  waiting for RBAC propagation…"
  sleep 15
fi

log "Writing secrets (values are not echoed)"
# RBAC can take a minute to propagate to the vault data plane, so retry.
set_secret() {
  local name="$1" value="$2"
  for attempt in 1 2 3 4 5 6; do
    if az keyvault secret set --vault-name "$KV_NAME" --name "$name" \
      --value "$value" --only-show-errors -o none 2>/dev/null; then
      echo "  $name written"
      return 0
    fi
    echo "  $name: waiting for Key Vault RBAC (attempt $attempt/6)…"
    sleep 10
  done
  echo "  ERROR: could not write $name. Grant yourself 'Key Vault Secrets Officer' on $KV_NAME and re-run." >&2
  return 1
}

set_secret "tmdb-token" "$TMDB_TOKEN"
set_secret "anthropic-api-key" "$ANTHROPIC_API_KEY"

# The web app reads secrets through Key Vault references, so its identity needs
# the data-plane role on the vault.
az role assignment create \
  --assignee "$PRINCIPAL_ID" --role "Key Vault Secrets User" \
  --scope "$KV_ID" --only-show-errors -o none

# ------------------------------------------------------------------- cosmos db
log "Cosmos DB serverless: $COSMOS_NAME"
if az cosmosdb show --name "$COSMOS_NAME" --resource-group "$RG" -o none 2>/dev/null; then
  echo "  already exists"
else
  az cosmosdb create \
    --name "$COSMOS_NAME" --resource-group "$RG" \
    --locations regionName="$LOCATION" failoverPriority=0 isZoneRedundant=false \
    --capabilities EnableServerless --default-consistency-level Session \
    --only-show-errors -o none
fi

az cosmosdb sql database create \
  --account-name "$COSMOS_NAME" --resource-group "$RG" \
  --name "$COSMOS_DB" --only-show-errors -o none 2>/dev/null || true

# default-ttl -1 enables TTL without a default expiry; the app sets per-item ttl.
az cosmosdb sql container create \
  --account-name "$COSMOS_NAME" --resource-group "$RG" \
  --database-name "$COSMOS_DB" --name "$COSMOS_CONTAINER" \
  --partition-key-path "/id" --ttl -1 --only-show-errors -o none 2>/dev/null || true

COSMOS_ENDPOINT="https://${COSMOS_NAME}.documents.azure.com:443/"

# Keyless Cosmos access from the app (no connection key in app settings).
az cosmosdb sql role assignment create \
  --account-name "$COSMOS_NAME" --resource-group "$RG" \
  --role-definition-id "00000000-0000-0000-0000-000000000002" \
  --principal-id "$PRINCIPAL_ID" --scope "/" \
  --only-show-errors -o none 2>/dev/null || true

# ------------------------------------------------------------- static web app
log "Static Web App: $SWA_NAME"
if az staticwebapp show --name "$SWA_NAME" --resource-group "$RG" -o none 2>/dev/null; then
  echo "  already exists"
else
  az staticwebapp create \
    --name "$SWA_NAME" --resource-group "$RG" --location "$LOCATION" \
    --sku Free --only-show-errors -o none
fi
SWA_HOST="$(az staticwebapp show --name "$SWA_NAME" --resource-group "$RG" \
  --query defaultHostname -o tsv)"
FRONTEND_ORIGIN="https://${SWA_HOST}"
API_ORIGIN="https://${APP_NAME}.azurewebsites.net"

# ------------------------------------------------------------- app settings
log "App settings (Key Vault references + Cosmos)"
az webapp config appsettings set \
  --name "$APP_NAME" --resource-group "$RG" --only-show-errors -o none \
  --settings \
    "TMDB_TOKEN=@Microsoft.KeyVault(SecretUri=${KV_URI}/secrets/tmdb-token/)" \
    "ANTHROPIC_API_KEY=@Microsoft.KeyVault(SecretUri=${KV_URI}/secrets/anthropic-api-key/)" \
    "ANTHROPIC_MODEL=${ANTHROPIC_MODEL}" \
    "ALLOWED_ORIGINS=${FRONTEND_ORIGIN}" \
    "CACHE_BACKEND=cosmos" \
    "COSMOS_ENDPOINT=${COSMOS_ENDPOINT}" \
    "COSMOS_DATABASE=${COSMOS_DB}" \
    "COSMOS_CONTAINER=${COSMOS_CONTAINER}" \
    "VERDICT_TTL_SECONDS=2592000" \
    "VERDICT_RATE_LIMIT=10" \
    "SCM_DO_BUILD_DURING_DEPLOYMENT=true" \
    "WEBSITES_PORT=8000"

az webapp config set \
  --name "$APP_NAME" --resource-group "$RG" \
  --startup-file "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2" \
  --always-on true \
  --only-show-errors -o none

az webapp restart --name "$APP_NAME" --resource-group "$RG" --only-show-errors -o none

# ------------------------------------------------------------------- summary
cat <<EOF

────────────────────────────────────────────────────────────────────────
Franchise Rater infrastructure is ready.

  Resource group     $RG
  API                $API_ORIGIN
  Frontend           $FRONTEND_ORIGIN
  Key Vault          $KV_URI
  Cosmos DB          $COSMOS_ENDPOINT ($COSMOS_DB/$COSMOS_CONTAINER)
  App Service name   $APP_NAME

Add these GitHub repository settings for .github/workflows/deploy.yml:

  Variables
    AZURE_WEBAPP_NAME = $APP_NAME
    API_BASE_URL      = $API_ORIGIN

  Secrets
    AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_SUBSCRIPTION_ID  (OIDC app registration)
    AZURE_STATIC_WEB_APPS_API_TOKEN

Fetch the Static Web App token with:
  az staticwebapp secrets list -n $SWA_NAME -g $RG --query properties.apiKey -o tsv

Verify the API after the first deploy:
  curl $API_ORIGIN/api/health
────────────────────────────────────────────────────────────────────────
EOF
