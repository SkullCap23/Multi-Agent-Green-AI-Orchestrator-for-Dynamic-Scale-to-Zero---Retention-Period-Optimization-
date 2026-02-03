#!/bin/bash
# AI Orchestrator - Human Approval Script (kubectl direct patching)
# This bypasses the API due to in-memory persistence issues

set -e

ANALYSIS_FILE="$1"
ACTION="$2"  # approve or reject
SUPERVISOR="$3"

if [ -z "$ANALYSIS_FILE" ] || [ -z "$ACTION" ] || [ -z "$SUPERVISOR" ]; then
    echo "Usage: $0 <analysis_file.json> <approve|reject> <supervisor_name>"
    exit 1
fi

if [ ! -f "$ANALYSIS_FILE" ]; then
    echo "Error: Analysis file not found: $ANALYSIS_FILE"
    exit 1
fi

# Extract data from analysis file
ANALYSIS_ID=$(jq -r '.analysis_id' "$ANALYSIS_FILE")
SERVICE_NAME=$(jq -r '.service' "$ANALYSIS_FILE")
NAMESPACE=$(jq -r '.namespace // "default"' "$ANALYSIS_FILE")

# Extract Master Agent recommendation from blackboard messages (second-to-last message)
MASTER_REC=$(jq -r '.blackboard_messages[-2].content' "$ANALYSIS_FILE" | python3 -c "
import sys, json, re
content = sys.stdin.read()
fields = {}
match = re.search(r'\"recommended_timeout_sec\":\s*(\d+\.?\d*)', content)
if match: fields['recommended_timeout_sec'] = float(match.group(1))
match = re.search(r'\"approval_required\":\s*(true|false)', content)
if match: fields['approval_required'] = match.group(1) == 'true'
match = re.search(r'\"risk_level\":\s*\"(\w+)\"', content)
if match: fields['risk_level'] = match.group(1)
print(json.dumps(fields))
" 2>/dev/null || echo '{}')

PROPOSED_TIMEOUT=$(echo "$MASTER_REC" | jq -r '.recommended_timeout_sec // "N/A"')
RISK_LEVEL=$(echo "$MASTER_REC" | jq -r '.risk_level // "N/A"')

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🧑‍💼 Human Supervisor Decision (Direct kubectl)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📋 Analysis ID: $ANALYSIS_ID"
echo "🎯 Service: $SERVICE_NAME"
echo "📦 Namespace: $NAMESPACE"
echo "⏱️  Proposed Timeout: ${PROPOSED_TIMEOUT}s"
echo "⚠️  Risk Level: $RISK_LEVEL"
echo "👤 Supervisor: $SUPERVISOR"
echo "🔔 Action: ${ACTION^^}"
echo ""

if [[ "$ACTION" == "reject" ]]; then
    echo "❌ DECISION: REJECTED BY SUPERVISOR"
    echo ""
    echo "📝 Reason for rejection?"
    read -p "   > " REASON
    
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "❌ ANALYSIS REJECTED"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "📝 Reason: $REASON"
    echo "👤 Rejected by: $SUPERVISOR"
    echo "📅 Timestamp: $(date)"
    echo ""
    echo "No changes applied to $SERVICE_NAME"
    
    # Log rejection
    echo "Logging rejection..."
    kubectl annotate ksvc "$SERVICE_NAME" -n "$NAMESPACE" \
        "ai-orchestrator/last-rejection=$ANALYSIS_ID" \
        "ai-orchestrator/rejected-by=$SUPERVISOR" \
        "ai-orchestrator/rejection-reason=$REASON" \
        "ai-orchestrator/rejection-time=$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
        --overwrite 2>/dev/null || echo "⚠️  Could not annotate service (may not exist)"
    
elif [[ "$ACTION" == "approve" ]]; then
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "✅ DECISION: APPROVED BY SUPERVISOR"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "👤 Approved by: $SUPERVISOR"
    echo "📅 Timestamp: $(date)"
    echo ""
    
    # Get current timeout
    CURRENT_TIMEOUT=$(kubectl get ksvc "$SERVICE_NAME" -n "$NAMESPACE" \
        -o jsonpath='{.spec.template.metadata.annotations.autoscaling\.knative\.dev/scale-to-zero-pod-retention-period}' 2>/dev/null || echo "unknown")
    
    echo "Current timeout: $CURRENT_TIMEOUT"
    echo "New timeout: ${PROPOSED_TIMEOUT}s"
    echo ""
    
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "🚀 Applying timeout change to Kubernetes..."
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    # Apply the timeout change using kubectl patch (correct location for autoscaling annotations)
    kubectl patch ksvc "$SERVICE_NAME" -n "$NAMESPACE" --type='json' \
        -p="[{\"op\": \"add\", \"path\": \"/spec/template/metadata/annotations/autoscaling.knative.dev~1scale-to-zero-pod-retention-period\", \"value\": \"${PROPOSED_TIMEOUT}s\"}]"
    
    if [ $? -eq 0 ]; then
        # Add approval metadata at service level
        kubectl annotate ksvc "$SERVICE_NAME" -n "$NAMESPACE" \
            "ai-orchestrator/last-analysis=$ANALYSIS_ID" \
            "ai-orchestrator/approved-by=$SUPERVISOR" \
            "ai-orchestrator/approval-time=$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
            "ai-orchestrator/applied-timeout=${PROPOSED_TIMEOUT}s" \
            --overwrite
        
        echo ""
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "✅ SUCCESS: Timeout updated"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "🎯 Service: $SERVICE_NAME"
        echo "📦 Namespace: $NAMESPACE"
        echo "⏱️  Old Timeout: $CURRENT_TIMEOUT"
        echo "⏱️  New Timeout: ${PROPOSED_TIMEOUT}s"
        echo "👤 Approved by: $SUPERVISOR"
        echo "📋 Analysis: $ANALYSIS_ID"
        echo ""
        echo "Verify with:"
        echo "  kubectl get ksvc $SERVICE_NAME -n $NAMESPACE -o jsonpath='{.spec.template.metadata.annotations}' | jq"
    else
        echo ""
        echo "❌ Failed to update timeout"
        exit 1
    fi
else
    echo "❌ Invalid action: $ACTION (use 'approve' or 'reject')"
    exit 1
fi
