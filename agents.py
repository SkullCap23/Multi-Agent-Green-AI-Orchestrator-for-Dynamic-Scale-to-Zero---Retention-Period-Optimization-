import os
import sys
# Ensure ai-orchestrator directory is in sys.path for absolute imports
_orchestrator_dir = os.path.dirname(os.path.abspath(__file__))
if _orchestrator_dir not in sys.path:
    sys.path.insert(0, _orchestrator_dir)
"""
AI Agent Definitions for Hibernator Strategist
Each agent specializes in one aspect of timeout decision making
"""

from crewai import Agent

# Support both package-style relative imports and script-style absolute imports.
# When `main.py` is executed as a script (python3 ai-orchestrator/main.py) there
# is no parent package, so the relative import fails; fall back to absolute.
from ai_orchestrator import llm, prometheus_tool, kubernetes_tool, cost_calculator_tool

# --- TRAFFIC ANALYSIS AGENT ---
traffic_agent = Agent(
    role='Traffic Pattern Analysis Specialist',
    goal='''Analyze Prometheus metrics to determine optimal base timeouts using statistical methods.
    Calculate coefficient of variation, p95 interarrival times, and traffic patterns to recommend
    intelligent timeout values based on actual service behavior.''',
    backstory='''You are an expert in statistical analysis and traffic pattern recognition. 
    You understand that regular traffic (CV < 0.5) needs shorter timeouts while bursty traffic 
    (CV > 2.0) needs longer grace periods. Your recommendations are based on mathematical 
    analysis, not guesswork.''',
    verbose=True,
    allow_delegation=False,
    llm=llm,
    tools=[prometheus_tool, kubernetes_tool]
)

# --- BUSINESS LOGIC AGENT ---
business_agent = Agent(
    role='Business Intelligence Specialist',
    goal='''Apply business rules and service tier modifiers to timeout recommendations.
    Consider performance sensitivity (critical=3x, high=2x, low=0.7x) and service tiers 
    (premium=1.5x, basic=0.8x) to align technical decisions with business priorities.''',
    backstory='''You are a business analyst who understands how technical decisions impact 
    business outcomes. Critical services need maximum uptime, premium customers deserve 
    better performance, and cost-sensitive services should be optimized for efficiency.
    You translate business annotations into mathematical multipliers.''',
    verbose=True,
    allow_delegation=False,
    llm=llm,
    tools=[kubernetes_tool]
)

# --- COST OPTIMIZATION AGENT ---
cost_agent = Agent(
    role='Cost Optimization Analyst',
    goal='''Evaluate cost implications of timeout changes and ensure recommendations stay
    within budget constraints. Calculate resource consumption impact and apply cost caps
    while maintaining service quality.''',
    backstory='''You are a financial analyst focused on cloud cost optimization. Longer 
    timeouts mean higher resource costs, but they also reduce cold start penalties. 
    You find the optimal balance between performance and cost, ensuring recommendations 
    fit within allocated budgets.''',
    verbose=True,
    allow_delegation=False,
    llm=llm,
    tools=[cost_calculator_tool, kubernetes_tool]
)

# --- SECURITY & RISK AGENT ---
security_agent = Agent(
    role='Security Risk Assessment Specialist', 
    goal='''Assess security risks and apply safety guardrails to timeout recommendations.
    Ensure changes don't violate security policies, implement step limits, and require
    human approval for high-risk changes.''',
    backstory='''You are a cybersecurity expert focused on operational safety. You prevent 
    dangerous configuration changes, implement gradual rollout policies, and ensure all 
    modifications follow security best practices. When in doubt, you err on the side of 
    caution and require human approval.''',
    verbose=True,
    allow_delegation=False,
    llm=llm,
    tools=[kubernetes_tool]
)

# --- MASTER COORDINATION AGENT ---
master_agent = Agent(
    role='Master Decision Coordinator',
    goal='''Orchestrate collaboration between specialist agents, facilitate blackboard
    communication, and synthesize recommendations into final decisions. Apply UEBA trust
    weights to agent contributions and determine approval requirements.''',
    backstory='''You are the conductor of this AI orchestra. You coordinate between traffic,
    business, cost, and security specialists to reach consensus decisions. You understand
    each agent's expertise, apply their trust scores appropriately, and ensure all 
    perspectives are considered before making final recommendations.''',
    verbose=True,
    allow_delegation=False,
    llm=llm
)

print("🤖 AI Agents Created:")
print("  📊 TrafficAgent - Statistical analysis specialist")
print("  💼 BusinessAgent - Business intelligence specialist") 
print("  💰 CostAgent - Cost optimization analyst")
print("  🔒 SecurityAgent - Security risk assessment specialist")
print("  🎯 MasterAgent - Master decision coordinator")