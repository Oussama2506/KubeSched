import tensorflow as tf
import numpy as np
from kubernetes import client, config, watch

# =======================
# Helper parsing functions
# =======================
def parse_cpu(cpu_str):
    """
    Convert Kubernetes CPU string to float cores.
    Examples:
      "1000m" -> 1.0
      "1930m" -> 1.93
      "2" -> 2.0
    """
    if cpu_str.endswith("m"):
        return float(cpu_str[:-1]) / 1000
    return float(cpu_str)

def parse_memory(mem_str):
    """
    Convert Kubernetes memory string to GB.
    Handles Ki, Mi, Gi units.
    """
    units = {"Ki": 1 / (1024 * 1024), "Mi": 1 / 1024, "Gi": 1}
    for unit, factor in units.items():
        if mem_str.endswith(unit):
            return float(mem_str.replace(unit, "")) * factor
    # Fallback: assume bytes → convert to GB
    return float(mem_str) / (1024 ** 3)

# =======================
# Load ML model
# =======================
model = tf.keras.models.load_model("memory_efficiency_model.h5", compile=False)

# Init Kubernetes client (inside cluster)
config.load_incluster_config()
v1 = client.CoreV1Api()
scheduler_name = "ai-scheduler"

# =======================
# Prediction function
# =======================
def predict_efficiency(features):
    input_data = np.array(features).reshape(1, -1)
    prediction = model.predict(input_data, verbose=0)
    return prediction[0][0]

# =======================
# Scheduling logic
# =======================
def schedule():
    w = watch.Watch()
    for event in w.stream(v1.list_pod_for_all_namespaces, timeout_seconds=0):
        pod = event['object']

        if pod.status.phase == "Pending" and pod.spec.scheduler_name == scheduler_name:
            pod_name = pod.metadata.name
            namespace = pod.metadata.namespace
            print(f"Scheduling pod: {pod_name}")

            nodes = v1.list_node().items
            scores = []

            for node in nodes:
                node_name = node.metadata.name

                # CPU and memory capacity
                cpu_capacity = parse_cpu(node.status.allocatable['cpu'])
                memory_capacity_gb = parse_memory(node.status.allocatable['memory'])

                # Pod capacity
                pod_capacity = int(node.status.allocatable.get('pods', 0))

                # Count current pods scheduled to this node
                all_pods = v1.list_pod_for_all_namespaces().items
                pod_count = sum(1 for p in all_pods if p.spec.node_name == node_name)

                # Disk pressure condition
                conditions = {cond.type: cond.status for cond in node.status.conditions}
                disk_pressure = 1 if conditions.get("DiskPressure") == "True" else 0

                # Mock CPU/memory usage ratio (replace with real metrics API later)
                cpu_usage_ratio = pod_count / pod_capacity if pod_capacity > 0 else 0
                memory_usage_ratio = pod_count / pod_capacity if pod_capacity > 0 else 0

                # Feature vector for AI model
                features = [
                    cpu_capacity,
                    memory_capacity_gb,
                    pod_count,
                    cpu_usage_ratio,
                    memory_usage_ratio,
                    pod_capacity,
                    disk_pressure
                ]

                score = predict_efficiency(features)
                scores.append((score, node_name))

            # Select best node
            best_node = sorted(scores, reverse=True)[0][1]
            print(f"Best node: {best_node}")

            # Bind pod to best node
            target = client.V1ObjectReference(kind="Node", api_version="v1", name=best_node)
            meta = client.V1ObjectMeta(name=pod_name, namespace=namespace)
            body = client.V1Binding(target=target, metadata=meta)

            try:
                v1.create_namespaced_binding(namespace=namespace, body=body)
                print(f"Pod {pod_name} bound to {best_node}")
            except Exception as e:
                print(f"Error binding pod: {e}")

if __name__ == "__main__":
    schedule()
