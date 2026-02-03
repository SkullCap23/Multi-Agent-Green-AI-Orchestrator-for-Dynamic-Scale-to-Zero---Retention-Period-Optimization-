Of course. Here is the complete, definitive, A-to-Z "Zero-to-Victory" script.

This single script incorporates every fix, every workaround, and every lesson we have learned through this entire process. It will take you from a completely fresh Cloud Shell session to a fully deployed application with a publicly accessible Grafana dashboard, ready for you to import your saved JSON file.

https://shell.cloud.google.com/?pli=1&show=ide%2Cterminal

---

### **The Complete, Final "Zero-to-Dashboard" Script**

**Objective:** To go from a fresh Cloud Shell session to a fully working demo environment with a complete, three-panel Grafana dashboard.

#### **Phase 1: Environment & Cluster Setup (The Foundation)**

*(Run these commands from your home `~` directory in a fresh Cloud Shell.)*

**1. Set Your Google Cloud Project:**
```bash
gcloud config set project our-card-456110-d5
```

**2. Delete Any Old Clusters & Firewall Rules (to ensure a 100% clean slate):**
```bash
gcloud container clusters delete scale-to-zero-cluster --region=us-central1 --quiet
gcloud compute firewall-rules delete allow-knative-internal --quiet
gcloud compute firewall-rules delete allow-grafana-access --quiet
```
*(It is perfectly normal for these `delete` commands to fail with a "not found" error if this is a fresh run.)*

**3. Create the Correct GKE Standard Cluster (with ALL fixes included):**
*(This single block of commands creates the necessary firewall rule and then builds the cluster with the correct addons and size.)*
```bash
echo "--- Creating firewall rule for internal cluster traffic ---"
gcloud compute firewall-rules create allow-knative-internal --network default --allow all --source-ranges "10.128.0.0/9" --quiet

echo "--- Creating GKE Standard cluster (this will take 5-10 minutes) ---"
gcloud container clusters create scale-to-zero-cluster --region=us-central1 --num-nodes=2 --machine-type=e2-medium --disk-size=50GB --addons=HttpLoadBalancing
```

**4. Connect `kubectl` to Your New Cluster:**
```bash
gcloud container clusters get-credentials scale-to-zero-cluster --region=us-central1
```

#### **Phase 2: Knative Installation & Application Deployment**

**5. Navigate to Your Project Directory:**
```bash
cd ~/CCproject/sample-app
```

**6. Install All Knative Components:**
```bash
echo "--- Installing Knative Components ---"
kubectl apply -f https://github.com/knative/serving/releases/download/knative-v1.14.0/serving-crds.yaml
kubectl apply -f https://github.com/knative/serving/releases/download/knative-v1.14.0/serving-core.yaml
kubectl apply -f https://github.com/knative/net-kourier/releases/download/knative-v1.14.0/kourier.yaml
kubectl patch configmap config-network -n knative-serving --type merge --patch '{"data":{"ingress-class":"kourier.ingress.networking.knative.dev"}}'
```

**7. Wait for Knative to Be Fully Ready:**
```bash
echo "--- Waiting for Knative to become ready (this can take a few minutes) ---"
kubectl wait --for=condition=Ready pods --all -n knative-serving --timeout=300s
```

**8. Deploy Your Microservice:**
*(This assumes your `knative-service.yaml` is the final, clean version with no probes.)*
```bash
kubectl apply -f knative-service.yaml
```

**9. Force the Public URL Generation for Your App:**
*(This fixes the "blind controller" bug.)*
```bash
echo "--- Waiting for Kourier Load Balancer to get a Public IP..."
while [ -z $(kubectl get service kourier -n kourier-system -o jsonpath='{.status.loadBalancer.ingress[0].ip}') ]; do
  echo "Waiting for IP..."
  sleep 5
done

echo "--- Public IP found! Patching config-domain..."
EXTERNAL_IP=$(kubectl get service kourier -n kourier-system -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
kubectl patch configmap config-domain -n knative-serving --type merge --patch "{\"data\":{\"$EXTERNAL_IP.sslip.io\":\"\"}}"
sleep 5
```

**10. Get and Save Your Public App URL:**
*(Run this, wait for the public `...sslip.io` URL to appear, then copy it to a notepad for your `k6` test.)*
```bash
echo "--- Waiting for Public App URL ---"
kubectl get ksvc sample-hibernator-app
```

#### **Phase 3: Monitoring Installation & Dashboard Setup**

**11. Install `kube-prometheus-stack` (with the discovery fix):**
```bash
echo "--- Manually installing Prometheus Operator CRDs ---"
kubectl apply -f https://raw.githubusercontent.com/prometheus-community/helm-charts/main/charts/kube-prometheus-stack/crds/crds.yaml

echo "--- CRITICAL: Waiting for the PodMonitor CRD to become ESTABLISHED ---"
kubectl wait --for condition=established --timeout=120s crd/podmonitors.monitoring.coreos.com

echo "--- Installing Prometheus & Grafana (skipping CRDs) ---"
helm install prometheus prometheus-community/kube-prometheus-stack --create-namespace --namespace monitoring --set crds.enabled=false
```

**12. Manually Create the `PodMonitor` for Knative:**
*(This is the crucial step that forces Prometheus to find the Knative metrics.)*
```bash
kubectl apply -f knative-podmonitor.yaml
```
*(This assumes your `knative-podmonitor.yaml` file from our previous steps is in the current directory.)*

**13. Wait for Monitoring Stack to be Ready:**
```bash
echo "--- Waiting for Monitoring Stack ---"
kubectl wait --for=condition=Ready pods --all -n monitoring --timeout=300s
```
**14. Expose Grafana with a Public IP and Firewall Rule:**
```bash
echo "--- Exposing Grafana ---"
kubectl patch service prometheus-grafana -n monitoring -p '{"spec": {"type": "LoadBalancer"}}'
GRAFANA_PORT=$(kubectl get service prometheus-grafana -n monitoring -o jsonpath='{.spec.ports[0].nodePort}')
gcloud compute firewall-rules create allow-grafana-access --network default --allow tcp:$GRAFANA_PORT --source-ranges 0.0.0.0/0 --quiet
```

**15. Get Your Public Grafana URL:**
*(Run this, wait for the `EXTERNAL-IP` to appear, then copy the IP address.)*
```bash
echo "--- Waiting for Grafana Public IP ---"
kubectl get service prometheus-grafana -n monitoring -w
```

# Phase 3: Monitoring (This is the completely corrected part)
# -------------------------------------------------------------------------

echo "--- Phase 3: Installing and Configuring Monitoring ---"

# STEP 1: Let Helm do the complete installation, including CRDs.
echo "--- Installing Prometheus & Grafana (Helm will manage CRDs) ---"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install prometheus prometheus-community/kube-prometheus-stack --create-namespace --namespace monitoring

# STEP 2: Use the robust 'until' loop to wait for the CRD to be ready.
# This is the guaranteed way to prevent the race condition.
echo "--- CRITICAL: Waiting for the PodMonitor CRD to be installed by Helm ---"
until kubectl get crd podmonitors.monitoring.coreos.com > /dev/null 2>&1; do
  echo "Waiting for CRD to be registered..."
  sleep 5
done

echo "--- SUCCESS: The PodMonitor CRD is now installed. ---"

# STEP 3: Now that the CRD is guaranteed to exist, we apply our custom monitor.
echo "--- Applying the Knative PodMonitor ---"
kubectl apply -f knative-podmonitor.yaml

# STEP 4: Expose Grafana
echo "--- Exposing Grafana ---"
kubectl patch service prometheus-grafana -n monitoring -p '{"spec": {"type": "LoadBalancer"}}'
GRAFANA_PORT=$(kubectl get service prometheus-grafana -n monitoring -o jsonpath='{.spec.ports[0].nodePort}')
gcloud compute firewall-rules create allow-grafana-access --network default --allow tcp:$GRAFANA_PORT --source-ranges 0.0.0.0/0 --quiet

echo "--- Waiting for Grafana Public IP ---"
kubectl get service prometheus-grafana -n monitoring -w

---
After completing this entire script, you can:
1.  Access the Grafana IP in your browser (login `admin`/`prom-operator`).
2.  **Import your saved `grafana_dashboard.json` file.**
3.  Run the `k6` test from your local PC to generate data.

This is the complete, definitive process.

### Phase 4: Deploy and Demonstrate the Adaptive Hibernator


16. Build and Push the Final Strategist Container Image:
(This assumes strategist.py and strategist.Dockerfile are the final, working v9 versions.)

```bash
echo "--- Building and pushing the Adaptive Hibernation Strategist image (v9) ---"
docker build -f strategist.Dockerfile -t docker.io/adityakothapalli23/hibernation-strategist:v9 .
docker push docker.io/adityakothapalli23/hibernation-strategist:v9
```

17. Deploy the Strategist's RBAC and CronJob:
(This assumes strategist-cronjob.yaml is the final version with correct RBAC and the v9 image tag.)
```bash
echo "--- Deploying the Strategist CronJob ---"
kubectl apply -f strategist-cronjob.yaml
```

18. Demonstrate the "No Traffic" State:
```bash
echo "--- DEMO STEP 1: VERIFYING 'NO TRAFFIC' STATE ---"
echo "Waiting for the next strategist cycle to complete..."
sleep 300 # Wait for 5 minutes for the job to run

LATEST_POD=$(kubectl get pods --selector=job-name --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1].metadata.name}')
echo "--- Logs from the latest strategist run (should detect NO traffic): ---"
kubectl logs $LATEST_POD

echo "--- Current timeout (should be 2m): ---"
kubectl get ksvc sample-hibernator-app -o yaml | grep "scale-to-zero-pod-retention-period"
```

19. Demonstrate the "With Traffic" Adaptation:
```bash
echo "--- DEMO STEP 2: GENERATING TRAFFIC & VERIFYING ADAPTATION ---"
echo "Running k6 test to generate traffic..."
k6 run test.js

echo "Traffic generated. Waiting for the next strategist cycle to complete..."
sleep 300 # Wait for 5 minutes for the job to see the new traffic

LATEST_POD=$(kubectl get pods --selector=job-name --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1].metadata.name}')
echo "--- Logs from the new strategist run (should detect traffic): ---"
kubectl logs $LATEST_POD

echo "--- New, adapted timeout (should now be 10m): ---"
kubectl get ksvc sample-hibernator-app -o yaml | grep "scale-to-zero-pod-retention-period"

echo "--- DEMO COMPLETE ---"
```

https://shell.cloud.google.com/?pli=1&show=ide%2Cterminal

gcloud config set project our-card-456110-d5

cd ~/CCproject/sample-app

./code tunnel --name my-gcp-project



kubectl get pods | grep sample-hibernator

gcloud auth login --no-launch-browser


------------------
# Auto Approval 
curl -s -X POST http://34.31.69.82/api/v1/analyze-service -H "Content-Type: application/json" -d '{"service_name": "sample-hibernator-app", "namespace": "default", "analysis_window_hours": 2, "business_context": {"performance_sensitivity": "normal", "service_tier": "standard"}}' -o analysis_v30_test.json && echo "Done" && wc -c analysis_v30_test.json

# Supervised Approval
curl -s -X POST http://34.31.69.82/api/v1/analyze-service -H "Content-Type: application/json" -d '{"service_name": "sample-hibernator-app", "namespace": "default", "analysis_window_hours": 2, "business_context": {"performance_sensitivity": "critical", "service_tier": "premium"}}' -o analysis_v30_test.json && echo "Done" && wc -c analysis_v30_test.json

jq -r '.blackboard_messages[-2].content' analysis_v30_test.json | python3 -c "
import sys, json, re
content = sys.stdin.read()
# Extract JSON from AgentFinish output
match = re.search(r'\"recommended_timeout_sec\":\s*(\d+\.?\d*)', content)
if match:
    print(f'recommended_timeout_sec: {match.group(1)}')
match = re.search(r'\"approval_required\":\s*(true|false)', content)
if match:
    print(f'approval_required: {match.group(1)}')
match = re.search(r'\"risk_level\":\s*\"(\w+)\"', content)
if match:
    print(f'risk_level: {match.group(1)}')
"


/home/aditya_adiy107/CCproject/sample-app/kubectl_approve.sh analysis_v30_test.json approve aditya

./kubectl_approve.sh analysis_v30_test.json reject aditya

kubectl get ksvc sample-hibernator-app -n default -o jsonpath='{.spec.template.metadata.annotations}' | jq

# Check auto approval logs

jq '{recommendation, auto_approved, status, approval_policy}' /home/aditya_adiy107/CCproject/sample-app/analysis_v30_test.json