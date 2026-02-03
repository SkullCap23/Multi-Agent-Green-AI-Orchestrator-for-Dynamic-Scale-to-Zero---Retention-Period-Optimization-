https://shell.cloud.google.com/?pli=1&show=ide%2Cterminal

---

### **The Complete, Final "Zero-to-Demo" Script**

**Objective:** To go from a fresh Cloud Shell session to a fully working, demonstrable scale-to-zero system in one clean sequence.

#### **Phase 1: Complete Environment Reset & Creation**

*(Run these commands from your home `~` directory.)*

**1. Set Your Google Cloud Project:**
*(You must do this every time you start a new Cloud Shell session)*
```bash
gcloud config set project our-card-456110-d5
```

**2. Delete Any Old Clusters (to ensure a clean slate):**
```bash
  gcloud container clusters delete scale-to-zero-cluster --region=us-central1
```
*(If it says "not found," that's perfect. If it asks to delete, type `Y` and press Enter. Wait for it to finish.)*

**3. Create the GKE Standard Cluster (with ALL fixes included):**
*(This single block of commands creates the necessary firewall rule and then builds the cluster with the correct addons and size.)*
```bash
echo "--- Setting up network for cluster ---"
NETWORK_NAME="default"
gcloud compute firewall-rules create allow-knative-internal --network $NETWORK_NAME --allow all --source-ranges "10.128.0.0/9" --quiet

echo "--- Creating GKE Standard cluster (this will take 5-10 minutes) ---"
gcloud container clusters create scale-to-zero-cluster --region=us-central1 --num-nodes=2 --machine-type=e2-medium --disk-size=50GB --addons=HttpLoadBalancing --enable-managed-prometheus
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

**6. Ensure `knative-service.yaml` is Correct:**
# knative-service.yaml
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: sample-hibernator-app
spec:
  template:
    metadata:
      annotations:
        autoscaling.knative.dev/scale-to-zero-pod-retention-period: "30s"
    spec:
      containers:
        - image: localhost:5001/scale-to-zero-app:v1 # <-- USE THE NEW REGISTRY PATH
          ports:
            - containerPort: 5000

**7. Install All Knative Components:**

```bash
echo "--- Installing Knative Components ---"
kubectl apply -f https://github.com/knative/serving/releases/download/knative-v1.14.0/serving-crds.yaml
kubectl apply -f https://github.com/knative/serving/releases/download/knative-v1.14.0/serving-core.yaml
kubectl apply -f https://github.com/knative/net-kourier/releases/download/knative-v1.14.0/kourier.yaml
kubectl patch configmap config-network -n knative-serving --type merge --patch '{"data":{"ingress-class":"kourier.ingress.networking.knative.dev"}}'
```

**8. Wait for Knative to Be Fully Ready:**
```bash
echo "--- Waiting for Knative to become ready (this can take a few minutes) ---"
kubectl wait --for=condition=Ready pods --all -n knative-serving --timeout=300s
```

**9. Deploy Your Microservice:**
```bash
kubectl apply -f knative-service.yaml
```

**10. Manually Patch the Domain to Generate the Public URL:**
*(This is the crucial step that fixes the "blind controller" bug.)*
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

**11. Get Your Public URL:**
*(Run this command and wait for the public `...sslip.io` URL to appear. Once it does, your system is ready for the demo.)*
```bash
echo "--- Waiting for Public URL ---"
kubectl get ksvc sample-hibernator-app -w
```
---

**12. In terminal 1 - Run Once (the address is subject to change)**
```bash
curl http://sample-hibernator-app.default.35.238.109.228.sslip.io
```

**13. In terminal 2**
```bash
kubectl get pods -w
```

Wait for the pod to die.