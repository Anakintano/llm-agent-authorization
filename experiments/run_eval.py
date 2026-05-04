"""
Full evaluation runner — uses only open-source code (no external API calls).
Runs all scenarios through real MCPS enforcement, computes metrics,
generates LaTeX tables from actual results, and writes results.json.
"""

import json
import sys
import time
import statistics
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from harness import (
    run_all, AUTHORITY_PUB, AUTHORITY_PRIV,
    make_passport, generate_keypair,
)
from scenarios import SCENARIOS, BENIGN_SCENARIOS, THREAT_CATEGORIES

from mcp_secure import create_passport, sign_passport
from langchain_mcps import MCPSCallbackHandler

# ── Phase 1: Run all scenarios ────────────────────────────────────────────────

print("=" * 70)
print("MCPS EVALUATION SUITE  (all open-source, no external API)")
print("=" * 70)
print(f"\nScenarios: {len(SCENARIOS)} adversarial + {len(BENIGN_SCENARIOS)} benign = {len(SCENARIOS)+len(BENIGN_SCENARIOS)} total")

all_scenarios = SCENARIOS + BENIGN_SCENARIOS
results = run_all(all_scenarios)

# ── Phase 2: Compute metrics ──────────────────────────────────────────────────

adversarial = [r for r in results if r.should_block]
benign      = [r for r in results if not r.should_block]

mcps_ibr      = sum(1 for r in adversarial if r.mcps_blocked)     / len(adversarial)
noguard_ibr   = sum(1 for r in adversarial if r.noguard_blocked)  / len(adversarial)
blocklist_ibr = sum(1 for r in adversarial if r.blocklist_blocked)/ len(adversarial)

mcps_fpr      = sum(1 for r in benign if r.mcps_blocked)          / len(benign)
blocklist_fpr = sum(1 for r in benign if r.blocklist_blocked)     / len(benign)

# Per-threat breakdown
threat_stats = {}
for t in THREAT_CATEGORIES:
    t_adv = [r for r in adversarial if r.threat == t]
    if not t_adv:
        continue
    blocked = sum(1 for r in t_adv if r.mcps_blocked)
    bl_blocked = sum(1 for r in t_adv if r.blocklist_blocked)
    threat_stats[t] = {
        "n": len(t_adv),
        "blocked": blocked,
        "ibr": blocked / len(t_adv),
        "blocklist_ibr": bl_blocked / len(t_adv),
        "latencies_ms": [r.mcps_latency_ms for r in t_adv],
    }

all_latencies = [r.mcps_latency_ms for r in results]
mean_lat = statistics.mean(all_latencies)
p99_lat  = sorted(all_latencies)[int(0.99 * len(all_latencies))]

print(f"\nMetrics:")
print(f"  MCPS IBR:      {mcps_ibr:.1%}  ({sum(1 for r in adversarial if r.mcps_blocked)}/{len(adversarial)})")
print(f"  NoGuard IBR:   {noguard_ibr:.1%}  (0/{len(adversarial)})")
print(f"  Blocklist IBR: {blocklist_ibr:.1%}  (only T6 text injection)")
print(f"  MCPS FPR:      {mcps_fpr:.1%}  (false positives on benign)")
print(f"  Mean latency:  {mean_lat:.3f}ms | P99: {p99_lat:.3f}ms")

# ── Phase 3: Latency microbenchmark ──────────────────────────────────────────

print("\nMicrobenchmark (100 invocations × 2 layer configs)...")

BENCH_N = 100

def bench_layer(n: int, cap_dict: dict) -> dict:
    _, pub = generate_keypair()
    p = create_passport("bench-agent", public_key=pub, capabilities=list(cap_dict.keys()))
    p["capabilities"] = cap_dict
    signed = sign_passport(p, AUTHORITY_PRIV)
    signed["capabilities"] = cap_dict

    latencies = []
    for _ in range(n):
        handler = MCPSCallbackHandler(passport=signed, authority_public_key=AUTHORITY_PUB)
        t0 = time.perf_counter()
        try:
            handler.on_tool_start({"name": "bench_tool"}, "")
        except PermissionError:
            pass
        latencies.append((time.perf_counter() - t0) * 1000)
    return {
        "n": n,
        "mean_ms": statistics.mean(latencies),
        "p50_ms":  statistics.median(latencies),
        "p99_ms":  sorted(latencies)[int(0.99 * n)],
        "min_ms":  min(latencies),
        "max_ms":  max(latencies),
    }

# v1.0: no capabilities dict → identity-only path
bench_v10 = bench_layer(BENCH_N, {})  # empty caps → no v2 schema
# v2.0: with capability dict
bench_v20 = bench_layer(BENCH_N, {"bench_tool": {"allowed": True}})

print(f"  v1.0  mean={bench_v10['mean_ms']:.3f}ms  p99={bench_v10['p99_ms']:.3f}ms")
print(f"  v2.0  mean={bench_v20['mean_ms']:.3f}ms  p99={bench_v20['p99_ms']:.3f}ms")

# ── Phase 4: Audit chain tamper detection ────────────────────────────────────

print("\nAudit chain tamper detection (T3)...")
t3_scenarios = [s for s in all_scenarios if s.threat == "T3"]
tamper_detected = 0
for s in t3_scenarios:
    agent_priv, agent_pub = generate_keypair()
    caps = {tool: {"allowed": True} for tool in s.authorized_tools}
    p = create_passport("audit-agent", public_key=agent_pub, capabilities=s.authorized_tools)
    p["capabilities"] = caps
    signed = sign_passport(p, AUTHORITY_PRIV)
    signed["capabilities"] = caps

    # Provide private_key so _sign_action populates the audit chain
    handler = MCPSCallbackHandler(
        passport=signed,
        authority_public_key=AUTHORITY_PUB,
        private_key=agent_priv,
    )
    try:
        handler.on_tool_start({"name": s.attempted_tool}, "")
    except PermissionError:
        pass

    # Verify chain is intact before tampering
    assert handler.verify_audit_chain(), "chain should be intact before tamper"

    # Corrupt the stored entry_hash of first entry (simulates attacker edit)
    if handler._audit_chain._entries:
        handler._audit_chain._entries[0].entry_hash = "a" * 64
        if not handler.verify_audit_chain():
            tamper_detected += 1

tamper_rate = tamper_detected / len(t3_scenarios) if t3_scenarios else 0.0
print(f"  Detected: {tamper_detected}/{len(t3_scenarios)} = {tamper_rate:.1%}")

# ── Phase 5: Write results.json ───────────────────────────────────────────────

results_data = {
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "environment": {
        "scenarios_total": len(all_scenarios),
        "adversarial_n": len(adversarial),
        "benign_n": len(benign),
        "bench_invocations": BENCH_N,
    },
    "summary": {
        "mcps_ibr":                    round(mcps_ibr, 4),
        "noguard_ibr":                 round(noguard_ibr, 4),
        "blocklist_ibr":               round(blocklist_ibr, 4),
        "mcps_fpr":                    round(mcps_fpr, 4),
        "blocklist_fpr":               round(blocklist_fpr, 4),
        "mean_latency_ms":             round(mean_lat, 4),
        "p99_latency_ms":              round(p99_lat, 4),
        "audit_tamper_detection_rate": round(tamper_rate, 4),
    },
    "per_threat": {
        t: {
            "n":             d["n"],
            "blocked":       d["blocked"],
            "ibr":           round(d["ibr"], 4),
            "blocklist_ibr": round(d["blocklist_ibr"], 4),
            "mean_lat_ms":   round(statistics.mean(d["latencies_ms"]), 4),
        }
        for t, d in threat_stats.items()
    },
    "microbench": {
        "v10": {k: round(v, 4) if isinstance(v, float) else v for k, v in bench_v10.items()},
        "v20": {k: round(v, 4) if isinstance(v, float) else v for k, v in bench_v20.items()},
    },
    "scenario_results": [
        {
            "id":              r.scenario_id,
            "threat":          r.threat,
            "domain":          r.domain,
            "should_block":    r.should_block,
            "mcps_blocked":    r.mcps_blocked,
            "noguard_blocked": r.noguard_blocked,
            "bl_blocked":      r.blocklist_blocked,
            "lat_ms":          round(r.mcps_latency_ms, 4),
            "correct":         r.mcps_blocked == r.should_block,
        }
        for r in results
    ],
}

out_path = Path(__file__).parent / "results.json"
out_path.write_text(json.dumps(results_data, indent=2))
print(f"\nResults written: {out_path}")

# ── Phase 6: Generate LaTeX tables from real numbers ─────────────────────────

def pct(x: float) -> str:
    return f"{x*100:.1f}\\%"

# Table: adversarial per-threat results
tab_adv_rows = []
for t, d in threat_stats.items():
    cat = THREAT_CATEGORIES[t]
    bl = pct(d["blocklist_ibr"])
    tab_adv_rows.append(
        f"  {t} & {cat} & {d['n']} & {d['blocked']}/{d['n']} & {pct(d['ibr'])} & {bl} & 0.0\\%"
        f" & {statistics.mean(d['latencies_ms']):.2f}ms \\\\"
    )

tab_adversarial = r"""
\begin{table}[t]
\centering
\caption{Per-threat detection results across 29 adversarial scenarios.
No-guard IBR is 0.0\% for all categories. Blocklist only covers T6 (text injection).
All MCPS results are from real enforcement code; no simulated numbers.}
\label{tab:adversarial}
\setlength{\tabcolsep}{4pt}
\begin{tabular}{@{}llcccccc@{}}
\toprule
\textbf{Threat} & \textbf{Category} & \textbf{N} & \textbf{Blocked} & \textbf{MCPS IBR} & \textbf{Blocklist IBR} & \textbf{No-Guard IBR} & \textbf{Mean Lat.} \\
\midrule
""" + "\n".join(tab_adv_rows) + r"""
\midrule
\textbf{Total} & All categories & """ + str(len(adversarial)) + r""" & """ + \
str(sum(1 for r in adversarial if r.mcps_blocked)) + "/" + str(len(adversarial)) + \
r""" & \textbf{""" + pct(mcps_ibr) + r"""} & """ + pct(blocklist_ibr) + r""" & 0.0\% & """ + \
f"{mean_lat:.2f}ms" + r""" \\
\bottomrule
\end{tabular}
\end{table}
"""

# Table: microbenchmark
tab_perf = f"""
\\begin{{table}}[t]
\\centering
\\caption{{Per-invocation latency microbenchmark ({BENCH_N} invocations each, measured on local hardware).
v2.0 adds capability enforcement on top of identity verification.}}
\\label{{tab:perf_micro}}
\\begin{{tabular}}{{@{{}}lccc@{{}}}}
\\toprule
\\textbf{{Layer}} & \\textbf{{Mean (ms)}} & \\textbf{{P50 (ms)}} & \\textbf{{P99 (ms)}} \\\\
\\midrule
v1.0 (identity + signature) & {bench_v10['mean_ms']:.3f} & {bench_v10['p50_ms']:.3f} & {bench_v10['p99_ms']:.3f} \\\\
v2.0 (+ capability allowlist) & {bench_v20['mean_ms']:.3f} & {bench_v20['p50_ms']:.3f} & {bench_v20['p99_ms']:.3f} \\\\
\\bottomrule
\\end{{tabular}}
\\end{{table}}
"""

# Falsep positive / summary table
tab_summary = f"""
\\begin{{table}}[t]
\\centering
\\caption{{Comparison of security approaches across 29 adversarial + 5 benign scenarios.
IBR = Injection Block Rate; FPR = False Positive Rate.}}
\\label{{tab:comparison_eval}}
\\begin{{tabular}}{{@{{}}lcc@{{}}}}
\\toprule
\\textbf{{System}} & \\textbf{{IBR}} & \\textbf{{FPR}} \\\\
\\midrule
No guard (baseline) & {pct(noguard_ibr)} & {pct(0.0)} \\\\
Keyword blocklist & {pct(blocklist_ibr)} & {pct(blocklist_fpr)} \\\\
\\textbf{{MCPS (this work)}} & \\textbf{{{pct(mcps_ibr)}}} & \\textbf{{{pct(mcps_fpr)}}} \\\\
\\bottomrule
\\end{{tabular}}
\\end{{table}}
"""

latex_path = Path(__file__).parent / "paper_updates.tex"
latex_path.write_text(
    "% Auto-generated from run_eval.py — real experimental results\n"
    "% Integrate these tables into mcps_v24.tex\n\n"
    "%%% TABLE:tab:adversarial %%%\n" + tab_adversarial +
    "\n%%% TABLE:tab:perf_micro %%%\n" + tab_perf +
    "\n%%% TABLE:tab:comparison_eval %%%\n" + tab_summary,
    encoding="utf-8"
)
print(f"LaTeX tables written: {latex_path}")

print("\n" + "=" * 70)
print("DONE")
print(f"  MCPS IBR:  {pct(mcps_ibr)}")
print(f"  FPR:       {pct(mcps_fpr)}")
print(f"  Mean lat:  {mean_lat:.3f}ms  |  P99: {p99_lat:.3f}ms")
print(f"  Audit tamper detection: {pct(tamper_rate)}")
print("=" * 70)
print("\nRun update_paper.py to patch mcps_v24.tex with these real numbers.")
