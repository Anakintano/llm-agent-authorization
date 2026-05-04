import time
import statistics
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend
import json, platform

# Generate key pair
private_key = ec.generate_private_key(ec.SECP256R1(), default_backend())
public_key = private_key.public_key()

# Test message (representative JWT payload ~200 bytes)
message = b'{"sub":"agent-1","iss":"mcps-authority","aud":"banking-service","exp":9999999999,"iat":1700000000,"jti":"abc123def456","capabilities":["transfer_funds","account_lookup"]}'

# Sign once
signature = private_key.sign(message, ec.ECDSA(hashes.SHA256()))

# Benchmark SIGN (1000 iterations)
ITERS = 1000
sign_times = []
for _ in range(ITERS):
    t0 = time.perf_counter()
    sig = private_key.sign(message, ec.ECDSA(hashes.SHA256()))
    sign_times.append((time.perf_counter() - t0) * 1000)  # ms

# Benchmark VERIFY (1000 iterations)
verify_times = []
for _ in range(ITERS):
    t0 = time.perf_counter()
    public_key.verify(signature, message, ec.ECDSA(hashes.SHA256()))
    verify_times.append((time.perf_counter() - t0) * 1000)  # ms

results = {
    "hardware": platform.processor() or platform.machine(),
    "python_version": platform.python_version(),
    "library": "cryptography (hazmat)",
    "algorithm": "ECDSA P-256 (SECP256R1) with SHA-256",
    "iterations": ITERS,
    "sign_ms": {
        "mean": round(statistics.mean(sign_times), 4),
        "median": round(statistics.median(sign_times), 4),
        "p99": round(sorted(sign_times)[int(ITERS*0.99)], 4),
        "min": round(min(sign_times), 4),
        "max": round(max(sign_times), 4)
    },
    "verify_ms": {
        "mean": round(statistics.mean(verify_times), 4),
        "median": round(statistics.median(verify_times), 4),
        "p99": round(sorted(verify_times)[int(ITERS*0.99)], 4),
        "min": round(min(verify_times), 4),
        "max": round(max(verify_times), 4)
    }
}

print(json.dumps(results, indent=2))

# Save
with open('experiments/comparison/ecdsa_latency_benchmark.json', 'w') as f:
    json.dump(results, f, indent=2)
print("Saved to experiments/comparison/ecdsa_latency_benchmark.json")
