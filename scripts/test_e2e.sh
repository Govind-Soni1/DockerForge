#!/bin/bash
# =============================================================================
# DockerForge — End-to-End Test Script
# Tests the full pipeline via API calls.
# =============================================================================

set -e

API_URL="${API_URL:-http://localhost:8000}"
FRONTEND_URL="${FRONTEND_URL:-http://localhost:3000}"

echo "========================================"
echo " DockerForge E2E Test Suite"
echo "========================================"
echo ""

# --- Test 1: Backend Health ---
echo "🔍 Test 1: Backend Health Check"
HEALTH=$(curl -sf "$API_URL/health" 2>/dev/null)
if echo "$HEALTH" | grep -q "healthy"; then
    echo "   ✅ Backend is healthy"
else
    echo "   ❌ Backend health check failed"
    exit 1
fi
echo ""

# --- Test 2: Frontend Reachable ---
echo "🔍 Test 2: Frontend Reachable"
HTTP_CODE=$(curl -sf -o /dev/null -w "%{http_code}" "$FRONTEND_URL" 2>/dev/null)
if [ "$HTTP_CODE" = "200" ]; then
    echo "   ✅ Frontend is reachable (HTTP $HTTP_CODE)"
else
    echo "   ❌ Frontend returned HTTP $HTTP_CODE"
    exit 1
fi
echo ""

# --- Test 3: API Docs ---
echo "🔍 Test 3: API Docs Available"
DOCS_CODE=$(curl -sf -o /dev/null -w "%{http_code}" "$API_URL/docs" 2>/dev/null)
if [ "$DOCS_CODE" = "200" ]; then
    echo "   ✅ API docs available at $API_URL/docs"
else
    echo "   ❌ API docs not available"
    exit 1
fi
echo ""

# --- Test 4: Forge Pipeline (requires OPENAI_API_KEY) ---
echo "🔍 Test 4: Forge Pipeline"
echo "   Submitting job for a sample Express.js repo..."

FORGE_RESPONSE=$(curl -sf -X POST "$API_URL/api/forge" \
    -H "Content-Type: application/json" \
    -d '{"github_url": "https://github.com/expressjs/express"}' 2>/dev/null || echo "FAILED")

if echo "$FORGE_RESPONSE" | grep -q "job_id"; then
    JOB_ID=$(echo "$FORGE_RESPONSE" | grep -o '"job_id":"[^"]*"' | cut -d'"' -f4)
    echo "   ✅ Job submitted: $JOB_ID"
    echo "   📡 Stream available at: $API_URL/api/stream/$JOB_ID"
    echo "   📊 Status available at: $API_URL/api/status/$JOB_ID"
else
    echo "   ⚠️  Forge endpoint returned: $FORGE_RESPONSE"
    echo "   (This may be expected if OPENAI_API_KEY is not set)"
fi
echo ""

# --- Test 5: Analyze Endpoint ---
echo "🔍 Test 5: Analyze Endpoint (standalone)"
ANALYZE_RESPONSE=$(curl -sf -X POST "$API_URL/api/analyze" \
    -H "Content-Type: application/json" \
    -d '{"github_url": "https://github.com/pallets/flask"}' 2>/dev/null || echo "FAILED")

if echo "$ANALYZE_RESPONSE" | grep -q "success"; then
    echo "   ✅ Analyze endpoint working"
else
    echo "   ⚠️  Analyze response: $ANALYZE_RESPONSE"
fi
echo ""

echo "========================================"
echo " E2E Tests Complete"
echo "========================================"
