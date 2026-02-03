# ai_orchestrator/init.py

"""
AI Orchestrator for Hibernator Strategist
Multi-Agent System for Intelligent Kubernetes Timeout Management
Based on the Agent Integration Plan.md - this creates:
- TrafficAgent: Statistical analysis of traffic patterns
- BusinessAgent: Business rule application
- CostAgent: Cost optimization and budget management
- SecurityAgent: Security guardrails and risk assessment
- Master Agent: Coordination and consensus building
- UEBA System: Trust scoring and behavior analytics
"""
import os
from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process
from crewai.llm import LLM  # Use CrewAI's LLM class like your proven working method
from pydantic import BaseModel
import json
from crewai.tools import BaseTool
from crewai.task import TaskOutput
import time
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import uuid

# Load environment variables
env_path = os.path.join(os.path.dirname(__file__), '.env')
load_dotenv(dotenv_path=env_path)

gemini_api_key = os.getenv("GEMINI_API_KEY")
if not gemini_api_key:
    # Fallback for environments where .env might not be loaded correctly
    gemini_api_key = "AIzaSyDO0P-a-J3ZcM2F1o22WQ8F4-a-9fK3B4A" 
if not gemini_api_key:
    raise ValueError("FATAL: GEMINI_API_KEY is not set in the .env file or as an environment variable.")

# --- LLM SETUP (YOUR PROVEN WORKING METHOD) ---
# Using CrewAI's LLM class with gemini/ prefix - this is what worked in your previous project

llm = LLM(
    model="gemini/gemini-2.5-flash-lite",
    config={
        "api_key": gemini_api_key,
        "temperature": 0.5
    }
)


# --- OUTPUT SCHEMAS ---
class TrafficAnalysis(BaseModel):
    mean_gap_sec: float
    p95_interarrival_sec: float
    coefficient_of_variation: float
    pattern_type: str
    base_timeout_sec: int
    confidence: float

class BusinessModifiers(BaseModel):
    performance_sensitivity_multiplier: float
    service_tier_multiplier: float
    combined_multiplier: float
    business_timeout_sec: int
    rationale: str

class CostAnalysis(BaseModel):
    current_cost_per_day: float
    projected_cost_per_day: float
    cost_delta: float
    within_budget: bool
    cost_capped_timeout_sec: int
    budget_rationale: str

class SecurityAssessment(BaseModel):
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    step_limit_applied: bool
    security_timeout_sec: int
    security_concerns: List[str]
    approval_required: bool

class MasterRecommendation(BaseModel):
    analysis_id: str
    service_name: str
    namespace: str
    current_timeout_sec: int
    recommended_timeout_sec: int
    confidence: float
    risk_level: str
    rationale: List[str]
    agent_contributions: Dict[str, dict]
    ueba_trust_scores: Dict[str, float]
    approval_required: bool
    timestamp: str


# --- BLACKBOARD SYSTEM ---
class BlackboardMessage(BaseModel):
    agent_name: str
    message_type: str  # PROPOSAL, CRITIQUE, VOTE, FINAL
    content: str
    data: dict
    timestamp: str
    round_number: int

class Blackboard:
    def __init__(self):
        self.messages: List[BlackboardMessage] = []
        self.current_round = 1

    def post_message(self, agent_name: str, message_type: str, content: str, data: dict = None):
        """Post a message to the blackboard"""
        message = BlackboardMessage(
            agent_name=agent_name,
            message_type=message_type,
            content=content,
            data=data or {},
            timestamp=datetime.now().isoformat(),
            round_number=self.current_round
        )
        self.messages.append(message)
        return message

    def get_messages_by_round(self, round_number: int) -> List[BlackboardMessage]:
        """Get all messages from a specific round"""
        return [msg for msg in self.messages if msg.round_number == round_number]

    def get_messages_by_agent(self, agent_name: str) -> List[BlackboardMessage]:
        """Get all messages from a specific agent"""
        return [msg for msg in self.messages if msg.agent_name == agent_name]

    def next_round(self):
        """Advance to the next round"""
        self.current_round += 1


# --- UEBA TRUST SYSTEM ---
class UEBASystem:
    def __init__(self):
        self.agent_trust_scores = {
            "TrafficAgent": 0.85,
            "BusinessAgent": 0.82,
            "CostAgent": 0.78,
            "SecurityAgent": 0.80
        }
        self.performance_history = []

    def get_trust_score(self, agent_name: str) -> float:
        """Get current trust score for an agent"""
        return self.agent_trust_scores.get(agent_name, 0.5)

    def update_trust_score(self, agent_name: str, outcome_data: dict):
        """Update trust score based on outcome feedback"""
        current_score = self.get_trust_score(agent_name)
        # Simple trust adjustment based on performance
        if outcome_data.get('success', False):
            adjustment = 0.05 * (1 - current_score)  # Diminishing returns
        else:
            adjustment = -0.1 * current_score  # Penalty proportional to current score
        new_score = max(0.1, min(0.99, current_score + adjustment))
        self.agent_trust_scores[agent_name] = new_score
        self.performance_history.append({
            'agent': agent_name,
            'timestamp': datetime.now().isoformat(),
            'old_score': current_score,
            'new_score': new_score,
            'outcome': outcome_data
        })

    def get_weighted_confidence(self, agent_contributions: Dict[str, float]) -> float:
        """Calculate weighted confidence based on agent trust scores"""
        total_weight = 0
        weighted_sum = 0
        for agent_name, contribution in agent_contributions.items():
            trust_score = self.get_trust_score(agent_name)
            weighted_sum += contribution * trust_score
            total_weight += trust_score
        return weighted_sum / total_weight if total_weight > 0 else 0.5

# Global instances
blackboard = Blackboard()
ueba_system = UEBASystem()


# --- CUSTOM TOOLS ---
class PrometheusQueryTool(BaseTool):
    name: str = "Query Prometheus Traffic Data"
    description: str = "Query Prometheus for traffic metrics and patterns from actual metrics"

    def _run(self, service_name: str, namespace: str, hours_back: int = 2) -> dict:
        """Query Prometheus for REAL traffic data using strategist's logic"""
        import sys
        import os
        # Import the real Prometheus query function from strategist
        sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from strategist import query_prometheus_traffic_data, calculate_intelligent_timeout
        
        print(f"🔍 TrafficAgent: Querying Prometheus for {service_name} traffic data...")
        
        # Get real timestamps from Prometheus
        timestamps = query_prometheus_traffic_data(service_name, namespace, hours_back)
        
        if not timestamps or len(timestamps) < 2:
            print(f"⚠️  TrafficAgent: No traffic data found, using safe defaults")
            return {
                "timestamps": [],
                "has_data": False,
                "reason": "No Prometheus traffic data available"
            }
        
        # Calculate gaps between requests
        gaps = []
        for i in range(1, len(timestamps)):
            gap = timestamps[i] - timestamps[i-1]
            gaps.append(gap)
        
        # Calculate statistics
        import numpy as np
        mean_gap = float(np.mean(gaps))
        p95_gap = float(np.percentile(gaps, 95))
        std_gap = float(np.std(gaps))
        cv = std_gap / mean_gap if mean_gap > 0 else 0
        
        print(f"📊 TrafficAgent: Found {len(timestamps)} requests, CV={cv:.2f}, p95={p95_gap:.1f}s")
        
        return {
            "timestamps": timestamps,
            "gaps": gaps,
            "mean_gap_sec": mean_gap,
            "p95_interarrival_sec": p95_gap,
            "coefficient_of_variation": cv,
            "std_deviation": std_gap,
            "has_data": True,
            "total_requests": len(timestamps)
        }

class KubernetesQueryTool(BaseTool):
    name: str = "Query Kubernetes Service Info"
    description: str = "Get current Kubernetes service configuration and annotations from actual cluster"

    def _run(self, service_name: str, namespace: str) -> dict:
        """Query REAL Kubernetes service info"""
        from kubernetes import client, config
        
        try:
            # Load k8s config
            try:
                config.load_incluster_config()
            except:
                config.load_kube_config()
            
            serving_v1 = client.CustomObjectsApi()
            
            print(f"🔍 BusinessAgent: Querying Kubernetes for {service_name} annotations...")
            
            # Get Knative service
            service = serving_v1.get_namespaced_custom_object(
                group="serving.knative.dev",
                version="v1",
                namespace=namespace,
                plural="services",
                name=service_name
            )
            
            # Extract current timeout
            current_timeout = 120  # default
            annotations = service.get("spec", {}).get("template", {}).get("metadata", {}).get("annotations", {})
            timeout_annotation = annotations.get("autoscaling.knative.dev/scale-to-zero-grace-period", "120s")
            current_timeout = int(timeout_annotation.replace('s', ''))
            
            # Extract business annotations (could be in service metadata or template metadata)
            service_annotations = service.get("metadata", {}).get("annotations", {})
            template_annotations = annotations
            
            # Look for performance-sensitivity and service-tier
            perf_sensitivity = (service_annotations.get("performance-sensitivity") or 
                              template_annotations.get("performance-sensitivity") or 
                              "normal")
            service_tier = (service_annotations.get("service-tier") or 
                          template_annotations.get("service-tier") or 
                          "standard")
            
            # Get replica info
            status = service.get("status", {})
            replicas = status.get("traffic", [{}])[0].get("percent", 0) / 100 if status.get("traffic") else 0
            
            print(f"📊 BusinessAgent: Found sensitivity={perf_sensitivity}, tier={service_tier}, timeout={current_timeout}s")
            
            return {
                "current_timeout": current_timeout,
                "annotations": {
                    "performance-sensitivity": perf_sensitivity,
                    "service-tier": service_tier
                },
                "all_annotations": {**service_annotations, **template_annotations},
                "replicas": replicas,
                "status": "ready",
                "has_data": True
            }
            
        except Exception as e:
            print(f"⚠️  BusinessAgent: Error querying Kubernetes: {e}")
            return {
                "current_timeout": 120,
                "annotations": {
                    "performance-sensitivity": "normal",
                    "service-tier": "standard"
                },
                "replicas": 0,
                "status": "error",
                "has_data": False,
                "error": str(e)
            }

class CostCalculatorTool(BaseTool):
    name: str = "Calculate Cost Impact"
    description: str = "Calculate cost impact of timeout changes"

    def _run(self, current_timeout: int, proposed_timeout: int) -> dict:
        """Calculate cost impact of timeout change"""
        # Mock cost calculation
        baseline_cost = 50.0  # $50/day
        baseline_timeout_multiplier = proposed_timeout / current_timeout if current_timeout > 0 else 1
        projected_cost = baseline_cost * baseline_timeout_multiplier
        budget_limit = 100.0
        within_budget = projected_cost < budget_limit
        # cost_capped_timeout_sec: if projected cost exceeds budget, propose a capped timeout
        cost_capped_timeout_sec = proposed_timeout if within_budget else int(current_timeout * (budget_limit / baseline_cost)) if baseline_cost > 0 else proposed_timeout
        budget_rationale = (
            f"Projected cost ${projected_cost:.2f}/day vs budget ${budget_limit:.2f}."
            if not within_budget else "Within budget"
        )
        cost_data = {
            "current_cost_per_day": baseline_cost,
            "projected_cost_per_day": projected_cost,
            "cost_delta": projected_cost - baseline_cost,
            "within_budget": within_budget,
            "cost_capped_timeout_sec": cost_capped_timeout_sec,
            "budget_rationale": budget_rationale
        }
        return cost_data

# Create tool instances
prometheus_tool = PrometheusQueryTool()
kubernetes_tool = KubernetesQueryTool()
cost_calculator_tool = CostCalculatorTool()

print("AI Orchestrator Core Module Loaded")
print(f"UEBA Trust Scores: {ueba_system.agent_trust_scores}")
print(f"Blackboard Ready: Round {blackboard.current_round}")