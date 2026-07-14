#!/bin/bash
# ==============================================================================
# MVP Boost - Deploy Script
# Deploys to Cloud Run
# ==============================================================================

set -e

# ==============================================================================
# Configuration
# ==============================================================================
PROJECT_ID="${GCP_PROJECT_ID:-your-project-id}"
REGION="${GCP_REGION:-asia-northeast1}"
SERVICE_NAME="${SERVICE_NAME:-mvp-boost}"
IMAGE_NAME="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"

# ==============================================================================
# Colors
# ==============================================================================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# ==============================================================================
# Functions
# ==============================================================================
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# ==============================================================================
# Pre-flight Checks
# ==============================================================================
log_info "Checking prerequisites..."

if ! command -v gcloud &> /dev/null; then
    log_error "gcloud CLI is not installed"
    exit 1
fi

if ! command -v docker &> /dev/null; then
    log_error "Docker is not installed"
    exit 1
fi

# ==============================================================================
# Build
# ==============================================================================
log_info "Building Docker image..."
docker build --target production -t "${IMAGE_NAME}:latest" .

# ==============================================================================
# Push
# ==============================================================================
log_info "Pushing to Container Registry..."
docker push "${IMAGE_NAME}:latest"

# ==============================================================================
# Deploy
# ==============================================================================
log_info "Deploying to Cloud Run..."
gcloud run deploy "${SERVICE_NAME}" \
    --image "${IMAGE_NAME}:latest" \
    --region "${REGION}" \
    --platform managed \
    --allow-unauthenticated \
    --memory 512Mi \
    --cpu 1 \
    --min-instances 0 \
    --max-instances 10 \
    --timeout 300s \
    --set-env-vars "ENVIRONMENT=production,DEBUG=false" \
    --set-secrets "NEON_DATABASE_URL=neon-database-url:latest" \
    --set-secrets "OPENAI_API_KEY=openai-api-key:latest" \
    --set-secrets "GOOGLE_AI_API_KEY=google-ai-api-key:latest" \
    --set-secrets "FIREBASE_PROJECT_ID=firebase-project-id:latest" \
    --set-secrets "FIREBASE_API_KEY=firebase-api-key:latest" \
    --set-secrets "SECRET_KEY=app-secret-key:latest" \
    --set-secrets "ALLOWED_ORIGINS=allowed-origins:latest"

# ==============================================================================
# Get URL
# ==============================================================================
log_info "Deployment complete!"
SERVICE_URL=$(gcloud run services describe "${SERVICE_NAME}" --region "${REGION}" --format 'value(status.url)')
log_info "Service URL: ${SERVICE_URL}"

# ==============================================================================
# Health Check
# ==============================================================================
log_info "Running health check..."
if curl -s "${SERVICE_URL}/health" | grep -q "ok"; then
    log_info "Health check passed!"
else
    log_warn "Health check failed or endpoint not responding"
fi
