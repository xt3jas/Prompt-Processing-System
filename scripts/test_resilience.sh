#!/bin/bash
# =============================================================================
# Resilience Test Script
# =============================================================================
# Tests crash recovery by:
# 1. Starting a workflow
# 2. Killing the worker mid-processing
# 3. Restarting the worker
# 4. Verifying the workflow completes
#
# Usage: ./scripts/test_resilience.sh
# =============================================================================

set -e

API_URL="${API_BASE_URL:-http://localhost:8000}"
TIMEOUT=120

echo "=============================================="
echo "  Resilience Test - Crash Recovery"
echo "=============================================="
echo ""

# Check if API is accessible
echo "[Step 1] Checking API health..."
if ! curl -s "${API_URL}/health" | grep -q "healthy"; then
    echo "ERROR: API is not healthy. Ensure stack is running: docker compose up -d"
    exit 1
fi
echo "✓ API is healthy"
echo ""

# Generate unique prompt ID
PROMPT_ID="resilience-test-$(date +%s)"
echo "[Step 2] Submitting long-running prompt..."
echo "  Prompt ID: ${PROMPT_ID}"

# Start a prompt in the background (curl will wait for response)
curl -s -X POST "${API_URL}/process" \
    -H "Content-Type: application/json" \
    -d "{
        \"user_id\": \"resilience-test\",
        \"prompt_id\": \"${PROMPT_ID}\",
        \"text\": \"This is a resilience test prompt that should survive a worker crash\",
        \"priority\": \"normal\"
    }" > /tmp/resilience_result.json 2>&1 &

CURL_PID=$!
echo "  Started request (PID: ${CURL_PID})"
echo ""

# Wait a moment for the workflow to start
sleep 2

# Kill the worker
echo "[Step 3] Killing worker container mid-processing..."
docker kill prompt_worker_normal 2>/dev/null || docker kill prompt_worker 2>/dev/null || true
echo "✓ Worker killed"
echo ""

# Wait a moment
sleep 3

# Restart the worker
echo "[Step 4] Restarting worker..."
docker compose up -d worker-normal 2>/dev/null || docker compose up -d worker 2>/dev/null
echo "✓ Worker restarted"
echo ""

# Wait for the curl to complete (workflow should resume)
echo "[Step 5] Waiting for workflow to complete (max ${TIMEOUT}s)..."
WAIT_COUNT=0
while kill -0 $CURL_PID 2>/dev/null; do
    WAIT_COUNT=$((WAIT_COUNT + 1))
    if [ $WAIT_COUNT -gt $TIMEOUT ]; then
        echo "ERROR: Timeout waiting for workflow completion"
        kill $CURL_PID 2>/dev/null || true
        exit 1
    fi
    sleep 1
    echo -n "."
done
echo ""
echo "✓ Request completed"
echo ""

# Check the result
echo "[Step 6] Verifying result..."
if [ -f /tmp/resilience_result.json ]; then
    RESULT=$(cat /tmp/resilience_result.json)
    echo "  Result: ${RESULT}"
    
    if echo "${RESULT}" | grep -q '"status":"completed"'; then
        echo ""
        echo "=============================================="
        echo "  ✓ RESILIENCE TEST PASSED"
        echo "=============================================="
        echo "  Workflow survived worker crash and completed successfully!"
        echo ""
        rm /tmp/resilience_result.json
        exit 0
    elif echo "${RESULT}" | grep -q '"status":"failed"'; then
        echo ""
        echo "=============================================="
        echo "  ✗ RESILIENCE TEST FAILED"
        echo "=============================================="
        echo "  Workflow failed after restart"
        echo ""
        rm /tmp/resilience_result.json
        exit 1
    fi
fi

echo ""
echo "=============================================="
echo "  ✗ RESILIENCE TEST INCONCLUSIVE"
echo "=============================================="
echo "  Could not determine workflow status"
echo ""
exit 1
