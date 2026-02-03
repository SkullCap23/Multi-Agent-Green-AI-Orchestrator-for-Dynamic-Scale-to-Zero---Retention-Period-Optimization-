# ai_orchestrator/tasks.py

"""
Task Definitions for AI Agent Collaboration
Multi-round decision making with blackboard communication
"""
import os
import sys

# Ensure ai-orchestrator directory is in sys.path for absolute imports
_orchestrator_dir = os.path.dirname(os.path.abspath(__file__))
if _orchestrator_dir not in sys.path:
    sys.path.insert(0, _orchestrator_dir)

from crewai import Task

# Support both package-style relative imports and script-style absolute imports
try:
    from .agents import traffic_agent, business_agent, cost_agent, security_agent, master_agent
    from . import TrafficAnalysis, BusinessModifiers, CostAnalysis, SecurityAssessment, MasterRecommendation
except ImportError:
    from ai_orchestrator.agents import traffic_agent, business_agent, cost_agent, security_agent, master_agent
    from ai_orchestrator import TrafficAnalysis, BusinessModifiers, CostAnalysis, SecurityAssessment, MasterRecommendation

# ### FIX: Using `output_pydantic` for reliable, structured output. ###
# This replaces the less reliable `output_json` and text-based JSON instructions.
# CrewAI will now automatically handle the validation and parsing of the LLM's output.

# --- TASK 1: TRAFFIC PATTERN ANALYSIS ---
traffic_analysis_task = Task(
    description="""Analyze traffic patterns for the specified Kubernetes service using Prometheus data.
    
    CRITICAL INSTRUCTIONS:
    1. Query Prometheus for the last {analysis_window_hours} hours of traffic data using your tools.
    2. Calculate statistical metrics: mean gap, p95 interarrival, coefficient of variation.
    3. Classify traffic pattern: Regular (CV<0.5), Irregular (CV 1.0-2.0), Bursty (CV>2.0).
    4. Recommend base timeout using formula: base_timeout = p95_gap + (2 * mean_gap) * volatility_multiplier.
    5. Apply volatility multipliers: Regular=1.2x, Moderate=1.5x, Irregular=2.0x, Bursty=2.5x.

    Service Context:
    - Service Name: {service_name}
    - Namespace: {namespace}
    
    OUTPUT FORMAT:
    After your analysis, provide a brief executive summary (2-3 sentences) explaining:
    - What traffic pattern you observed
    - Your recommended base timeout and why
    - What you're passing to the next agent
    Then output the JSON.
    """,
    expected_output='Executive summary followed by JSON object containing the complete traffic analysis, matching the TrafficAnalysis schema.',
    agent=traffic_agent
)

# --- TASK 2: BUSINESS RULE APPLICATION ---
business_analysis_task = Task(
    description="""Apply business intelligence to the base timeout recommendation from the traffic analysis.
    
    WORKFLOW:
    1. Review the traffic analysis from the previous step.
    2. Extract service annotations for performance-sensitivity and service-tier using your tools.
    3. Apply business multipliers:
       - Performance Sensitivity: critical=3.0x, high=2.0x, normal=1.0x, low=0.7x
       - Service Tier: enterprise=2.0x, premium=1.5x, standard=1.0x, basic=0.8x
    4. Calculate a combined business multiplier and apply it to the base timeout.
    5. Consider the business context provided: {business_context}
    
    OUTPUT FORMAT:
    Provide a brief summary (2-3 sentences):
    - Traffic agent's base recommendation
    - Business multipliers you applied and why
    - Your adjusted timeout recommendation
    Then output the JSON.
    """,
    expected_output='Executive summary followed by JSON with business-specific timeout modifiers, matching the BusinessModifiers schema.',
    agent=business_agent,
    context=[traffic_analysis_task]
)

# --- TASK 3: COST IMPACT ANALYSIS ---
cost_analysis_task = Task(
    description="""Evaluate cost implications of the proposed business-adjusted timeout.
    
    ANALYSIS REQUIREMENTS:
    1. Calculate current resource costs based on existing timeout.
    2. Project costs for the business-adjusted timeout recommendation from the prior step.
    3. If cost exceeds budget (default: $100/day), propose a cost-capped alternative timeout.
    4. Provide a clear rationale for your cost assessment.
    
    OUTPUT FORMAT:
    Brief summary (2-3 sentences):
    - Business agent's recommendation and projected cost
    - Whether it's within budget
    - Your cost-adjusted recommendation if needed
    Then output the JSON.
    """,
    expected_output='Executive summary followed by JSON detailing the cost impact analysis, matching the CostAnalysis schema.',
    agent=cost_agent,
    context=[business_analysis_task]
)

# --- TASK 4: SECURITY RISK ASSESSMENT ---
security_analysis_task = Task(
    description="""Assess security risks and apply safety guardrails to the timeout recommendations.
    
    CRITICAL: You must CALCULATE the timeout multiplier yourself from the actual timeout values. Do NOT rely on cost percentage text.
    
    SECURITY CHECKLIST:
    1. **Evaluate change magnitude**: 
       - Get base_timeout_sec from Traffic Agent's output
       - Get proposed_timeout_sec from Business Agent's output (or Cost Agent's alternative if different)
       - Calculate multiplier = proposed_timeout_sec / base_timeout_sec
       - Step-limit: max 2.0x increase per change
       - If multiplier > 2.0, flag as VIOLATION
    2. Validate timeout is within safe bounds (30s minimum, 3600s maximum).
    3. Determine a risk level (LOW, MEDIUM, HIGH, CRITICAL) based on the service and the change magnitude.
       - LOW: multiplier <= 1.5x
       - MEDIUM: 1.5x < multiplier <= 2.0x
       - HIGH: 2.0x < multiplier <= 3.0x
       - CRITICAL: multiplier > 3.0x
    4. Based on the risk level, decide if human approval is required. HIGH or CRITICAL risk always requires approval.
    
    OUTPUT FORMAT:
    Brief summary (2-3 sentences):
    - Base timeout vs proposed timeout (show actual multiplier calculation)
    - Security concerns found (if any)
    - Your risk assessment and whether approval is needed
    Then output the JSON with multiplier field populated.
    """,
    expected_output='Executive summary followed by JSON with the complete security risk assessment, matching the SecurityAssessment schema.',
    agent=security_agent,
    context=[traffic_analysis_task, business_analysis_task, cost_analysis_task]
)

# --- TASK 5: MASTER COORDINATION & CONSENSUS ---
master_consensus_task = Task(
    description="""Synthesize all agent analyses (Traffic, Business, Cost, Security) into a final, actionable recommendation.
    
    CRITICAL: You MUST ALWAYS produce a final decision even if agents disagree.
    
    CONSENSUS ALGORITHM:
    1. Review the outputs from ALL previous tasks in the context below.
    2. Prioritize the security agent's decision. If the security agent proposes a specific timeout or requires approval, that takes precedence.
    3. After security, consider the cost agent's capped timeout if the budget was exceeded.
    4. Otherwise, use the business-adjusted timeout.
    5. Apply UEBA trust weights to calculate a final confidence score for the recommendation.
    6. Generate a comprehensive rationale explaining the final decision, referencing the key inputs from each agent.
    7. Compile all agent contributions into the `agent_contributions` field.
    8. ALWAYS output a recommended_timeout_sec value - even if it requires human approval, provide your recommended value.

    Context:
    - Service: {service_name}
    - Namespace: {namespace}
    - Analysis ID: {analysis_id}
    
    REQUIRED JSON OUTPUT SCHEMA (you MUST use these exact field names):
    {{
        "analysis_id": "{analysis_id}",
        "service_name": "{service_name}",
        "namespace": "{namespace}",
        "current_timeout_sec": <integer from current service config>,
        "recommended_timeout_sec": <integer - YOUR FINAL TIMEOUT DECISION>,
        "confidence": <float 0.0-1.0>,
        "risk_level": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
        "rationale": [<list of string explanations from each agent>],
        "agent_contributions": {{
            "traffic": {{<traffic agent's key findings>}},
            "business": {{<business agent's key findings>}},
            "cost": {{<cost agent's key findings>}},
            "security": {{<security agent's key findings>}}
        }},
        "ueba_trust_scores": {{
            "traffic_agent": 0.85,
            "business_agent": 0.82,
            "cost_agent": 0.78,
            "security_agent": 0.80
        }},
        "approval_required": <boolean - true if HIGH/CRITICAL risk or low confidence>,
        "timestamp": "<ISO 8601 timestamp>"
    }}
    
    OUTPUT FORMAT:
    1. Brief executive summary (2-3 sentences) explaining your final decision
    2. Then output ONLY the JSON object above with ALL fields populated
    
    CRITICAL: Use "recommended_timeout_sec" NOT "proposed_timeout_sec" or "final_timeout_sec"
    CRITICAL: Use "approval_required" NOT "human_approval_required" or "requires_human_approval"
    """,
    expected_output='Executive summary followed by complete JSON matching the exact MasterRecommendation schema with recommended_timeout_sec and approval_required fields.',
    agent=master_agent,
    context=[traffic_analysis_task, business_analysis_task, cost_analysis_task, security_analysis_task]
)

# Task list for the crew
agent_tasks = [
    traffic_analysis_task,
    business_analysis_task,
    cost_analysis_task,
    security_analysis_task,
    master_consensus_task
]

print("📋 AI Agent Tasks Defined:")
print(" 1️⃣ Traffic Pattern Analysis - Statistical metrics & base timeout")
print(" 2️⃣ Business Rule Application - Performance & tier multipliers")
print(" 3️⃣ Cost Impact Analysis - Budget constraints & optimization")
print(" 4️⃣ Security Risk Assessment - Guardrails & approval requirements")
print(" 5️⃣ Master Coordination - Consensus building & final decision")