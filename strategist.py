import os
import time
import requests
import numpy as np
from kubernetes import client, config
from datetime import datetime, timedelta, timezone
import logging
import json
import math

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def query_prometheus_traffic_data(service_name, namespace, hours_back=2):
\
    prometheus_url = os.getenv('PROMETHEUS_URL', 'http://localhost:9090')
    
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=hours_back)
    
    queries = [
        f'''container_network_receive_bytes_total{{pod=~"sample-hibernator-app.*"}}''',
        
        f'''container_network_transmit_bytes_total{{pod=~"sample-hibernator-app.*"}}''',
        
        f'''container_cpu_usage_seconds_total{{pod=~"sample-hibernator-app.*"}}''',
        
        f'''increase(container_network_receive_bytes_total{{pod=~"sample-hibernator-app.*"}}[10s])''',
        
        f'''http_requests_total{{job="monitoring/sample-hibernator-app-monitor"}}'''
    ]
    
    for i, query in enumerate(queries):
        try:
            logger.info(f"Trying Prometheus query {i+1}/{len(queries)} for traffic analysis...")
            logger.info(f"Query: {query.strip()}")
            
            params = {
                'query': query.strip(),
                'start': start_time.isoformat() + 'Z', 
                'end': end_time.isoformat() + 'Z',
                'step': '15s'
            }
            
            response = requests.get(f"{prometheus_url}/api/v1/query_range", params=params, timeout=30)
            
            if response.status_code != 200:
                logger.warning(f"Query {i+1} failed with status {response.status_code}: {response.text[:200]}")
                continue
                
            data = response.json()
            
            if data.get('status') != 'success':
                logger.warning(f"Query {i+1} unsuccessful: {data}")
                continue
                
            request_timestamps = []
            results = data.get('data', {}).get('result', [])
            
            for result in results:
                values = result.get('values', [])
                logger.info(f"Query {i+1} returned {len(values)} time series values")
                
                prev_value = None
                for timestamp, value in values:
                    current_value = float(value)
                    
                    if 'increase(' in query:
                        if current_value > 0:
                            request_timestamps.append(float(timestamp))
                            logger.debug(f"Found activity at {timestamp}: {value}")
                    else:
                        if prev_value is not None and current_value > prev_value:
                            request_timestamps.append(float(timestamp))
                            logger.debug(f"Found increase at {timestamp}: {prev_value} → {current_value}")
                        prev_value = current_value
            
            if request_timestamps:
                logger.info(f"Query {i+1} successful! Found {len(request_timestamps)} data points over {hours_back}h")
                return sorted(request_timestamps)
            else:
                logger.info(f"Query {i+1} returned no traffic data")
            
        except Exception as e:
            logger.warning(f"Query {i+1} failed: {e}")
            continue
    
    logger.warning("All Prometheus queries failed - no traffic data available")
    return None


def calculate_intelligent_timeout(request_timestamps, min_timeout=30, max_timeout=3600):
    
    if not request_timestamps or len(request_timestamps) < 2:
        logger.warning("Insufficient traffic data for statistical analysis")
        return min_timeout
    
    gaps = []
    for i in range(1, len(request_timestamps)):
        gap = request_timestamps[i] - request_timestamps[i-1]
        gaps.append(gap)
    
    if not gaps:
        return min_timeout
    
    gaps = np.array(gaps)
    
    mean_gap = np.mean(gaps)
    median_gap = np.median(gaps)
    std_gap = np.std(gaps)
    percentile_95 = np.percentile(gaps, 95)
    percentile_90 = np.percentile(gaps, 90)
    
    logger.info(f"TRAFFIC PATTERN ANALYSIS:")
    logger.info(f"  Mean gap between requests: {mean_gap:.1f}s")
    logger.info(f"  Median gap: {median_gap:.1f}s")
    logger.info(f"  Standard deviation: {std_gap:.1f}s") 
    logger.info(f"  95th percentile gap: {percentile_95:.1f}s")
    logger.info(f"  90th percentile gap: {percentile_90:.1f}s")
    
    
    gap_ratio = mean_gap / percentile_95 if percentile_95 > 0 else 1
    
    base_timeout = percentile_95 + (mean_gap * 2)
    
    cv = std_gap / mean_gap if mean_gap > 0 else 1
    
    if cv < 0.5:  
        multiplier = 1.2  
        pattern_type = "Highly Regular"
    elif cv < 1.0:  
        multiplier = 1.5  
        pattern_type = "Moderately Regular"
    elif cv < 2.0:  
        multiplier = 2.0  
        pattern_type = "Irregular"
    else: 
        multiplier = 2.5  
        pattern_type = "Highly Bursty"
    
    calculated_timeout = base_timeout * multiplier
    
    calculated_timeout = max(min_timeout, min(calculated_timeout, max_timeout))
    
    logger.info(f"Detected {pattern_type} traffic (CV: {cv:.2f})")
    logger.info(f"INTELLIGENT TIMEOUT CALCULATED: {calculated_timeout:.1f}s")
    
    return calculated_timeout


def apply_business_modifiers(base_timeout, annotations):

    performance_sensitivity = annotations.get('performance-sensitivity')
    service_tier = annotations.get('service-tier', 'standard')
    
    multiplier = 1.0
    modifiers_applied = []
    
    if performance_sensitivity == "critical":
        multiplier *= 3.0 
        modifiers_applied.append("Critical Service (3.0x)")
    elif performance_sensitivity == "high":
        multiplier *= 2.0
        modifiers_applied.append("High Priority (2.0x)")
    elif performance_sensitivity == "low":
        multiplier *= 0.7  
        modifiers_applied.append("Low Priority (0.7x)")
    
    if service_tier == "premium":
        multiplier *= 1.5
        modifiers_applied.append("Premium Tier (1.5x)")
    elif service_tier == "basic":
        multiplier *= 0.8
        modifiers_applied.append("Basic Tier (0.8x)")
    
    final_timeout = base_timeout * multiplier
    
    if modifiers_applied:
        logger.info(f"Applied business modifiers: {', '.join(modifiers_applied)}")
        logger.info(f"Intelligent base: {base_timeout:.1f}s → Business-adjusted: {final_timeout:.1f}s")
    else:
        logger.info("No business modifiers applied - using pure intelligence")
    
    return final_timeout


def check_recent_pod_activity(v1, namespace, minutes_back=10):

    try:
        pods = v1.list_namespaced_pod(namespace=namespace)
        
        current_time = datetime.utcnow()
        cutoff_time = current_time - timedelta(minutes=minutes_back)
        
        recent_pods = 0
        for pod in pods.items:
            labels = pod.metadata.labels or {}
            if labels.get('serving.knative.dev/configuration') == 'sample-hibernator-app':
                
                creation_time = pod.metadata.creation_timestamp.replace(tzinfo=None)
                
                if creation_time >= cutoff_time:
                    recent_pods += 1
                    logger.info(f"🔍 Found recent pod: {pod.metadata.name} (created: {creation_time})")
        
        logger.info(f"Found {recent_pods} recently created pods in the last {minutes_back} minutes")
        return recent_pods > 0
        
    except Exception as e:
        logger.error(f"Error checking pod activity: {e}")
        return False


def update_knative_service_timeout(serving_v1, namespace, service_name, timeout_seconds):

    try:
        service = serving_v1.get_namespaced_custom_object(
            group="serving.knative.dev",
            version="v1",
            namespace=namespace,
            plural="services",
            name=service_name
        )
        
        if 'metadata' not in service:
            service['metadata'] = {}
        if 'annotations' not in service['metadata']:
            service['metadata']['annotations'] = {}
        
        if 'spec' not in service:
            service['spec'] = {}
        if 'template' not in service['spec']:
            service['spec']['template'] = {}
        if 'metadata' not in service['spec']['template']:
            service['spec']['template']['metadata'] = {}
        if 'annotations' not in service['spec']['template']['metadata']:
            service['spec']['template']['metadata']['annotations'] = {}
        
        # Ensure timeout has 's' suffix for Knative
        timeout_str = f"{timeout_seconds}s" if isinstance(timeout_seconds, (int, float)) else str(timeout_seconds)
        if not timeout_str.endswith('s'):
            timeout_str += 's'
        
        service['spec']['template']['metadata']['annotations']['autoscaling.knative.dev/scale-to-zero-pod-retention-period'] = timeout_str
        
        serving_v1.patch_namespaced_custom_object(
            group="serving.knative.dev",
            version="v1",
            namespace=namespace,
            plural="services",
            name=service_name,
            body=service
        )
        
        logger.info(f"Updated {service_name} timeout to {timeout_seconds}")
        
    except Exception as e:
        logger.error(f"Error updating service timeout: {e}")
        raise


def main():
    try:
        try:
            config.load_incluster_config()
            logger.info("Loaded in-cluster Kubernetes config")
        except:
            config.load_kube_config()
            logger.info("Loaded local Kubernetes config")
        
        v1 = client.CoreV1Api()
        serving_v1 = client.CustomObjectsApi()
        
        service_name = os.environ.get('TARGET_SERVICE', "sample-hibernator-app")
        namespace = os.environ.get('TARGET_NAMESPACE', "default")
        
        logger.info(f"Analyzing service: {service_name} in namespace: {namespace}")
        
        annotations = {}
        try:
            ksvc = serving_v1.get_namespaced_custom_object(
                group="serving.knative.dev",
                version="v1", 
                namespace=namespace,
                plural="services",
                name=service_name
            )
            annotations = ksvc.get('metadata', {}).get('annotations', {})
            if annotations:
                logger.info(f"Found business annotations: {annotations}")
            else:
                logger.info("No business annotations found")
            
        except Exception as e:
            logger.warning(f"Could not retrieve service annotations: {e}")
        
        logger.info("Attempting intelligent traffic pattern analysis...")
        analysis_hours = float(os.environ.get('ANALYSIS_HOURS', '2'))  
        logger.info(f"Analysis window: {analysis_hours} hours")
        request_timestamps = query_prometheus_traffic_data(service_name, namespace, hours_back=analysis_hours)
        
        if request_timestamps and len(request_timestamps) >= 2:
            logger.info("Calculating custom timeout... ")
            
            base_timeout = calculate_intelligent_timeout(request_timestamps)
            final_timeout = apply_business_modifiers(base_timeout, annotations)
            timeout_seconds = f"{int(final_timeout)}s"
            
        else:
            logger.info("Traffic data unavailable - falling back to pod activity analysis")
            
            recent_activity = check_recent_pod_activity(v1, namespace)
            
            if recent_activity:
                base_timeout = 600 
                logger.info("Service appears ACTIVE - using extended timeout")
            else:
                base_timeout = 120 
                logger.info("Service appears IDLE - using quick hibernation")
            
            final_timeout = apply_business_modifiers(base_timeout, annotations)
            timeout_seconds = f"{int(final_timeout)}s"
            
            logger.info("Using fallback logic with intelligent business modifiers")
        
        update_knative_service_timeout(serving_v1, namespace, service_name, timeout_seconds)
        logger.info(f"Successfully applied timeout: {timeout_seconds}")
        
        if request_timestamps:
            logger.info(f" Analyzed {len(request_timestamps)} data points to derive {timeout_seconds}")
        
        logger.info("Hibernation Strategist execution completed successfully!")
        
    except Exception as e:
        logger.error(f"Error in main execution: {e}")
        raise

if __name__ == "__main__":
    main()