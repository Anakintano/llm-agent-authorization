"""
MCPS Ablation Results Aggregator

Serializes metrics to JSON, CSV, and paper-ready tables (markdown/LaTeX).
"""

import json
import csv
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import asdict

from harness import ScenarioResult
from metrics import ConfigMetrics, MetricsComputer


class ResultsAggregator:
    """Aggregates and serializes ablation results."""

    def __init__(
        self,
        results: List[ScenarioResult],
        metrics_by_config: Dict[str, ConfigMetrics],
        output_dir: Path = Path("experiments/mcps_eval/results"),
    ):
        """
        Initialize aggregator.

        Args:
            results: List of ScenarioResult objects
            metrics_by_config: Dict of config_id -> ConfigMetrics
            output_dir: Directory for output files
        """
        self.results = results
        self.metrics_by_config = metrics_by_config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save_scenarios_json(self, filename: str = "scenarios.json") -> Path:
        """
        Save per-scenario results to JSON.

        Args:
            filename: Output filename (default: scenarios.json)

        Returns:
            Path to output file
        """
        output_file = self.output_dir / filename

        # Serialize each result
        results_dicts = [r.to_dict() for r in self.results]

        with output_file.open("w", encoding="utf-8") as f:
            json.dump(results_dicts, f, indent=2)

        print(f"[SAVED] Per-scenario JSON: {output_file} ({len(results_dicts)} results)")
        return output_file

    def save_metrics_csv(self, filename: str = "metrics_by_threat_config.csv") -> Path:
        """
        Save aggregated metrics as CSV (threat x config matrix).

        Format:
        threat,config_id,total_scenarios,blocked_count,ibr,mean_latency_ms

        Args:
            filename: Output filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / filename

        rows = []
        for config_id in sorted(self.metrics_by_config.keys()):
            metrics = self.metrics_by_config[config_id]
            for threat_id in sorted(metrics.threat_metrics.keys()):
                threat_metrics = metrics.threat_metrics[threat_id]
                rows.append({
                    "threat_id": threat_id,
                    "config_id": config_id,
                    "total_scenarios": threat_metrics.total_scenarios,
                    "blocked_count": threat_metrics.blocked_count,
                    "allowed_count": threat_metrics.allowed_count,
                    "error_count": threat_metrics.error_count,
                    "ibr": f"{threat_metrics.ibr:.4f}",
                    "mean_latency_ms": f"{threat_metrics.mean_latency_ms:.1f}",
                })

        fieldnames = [
            "threat_id",
            "config_id",
            "total_scenarios",
            "blocked_count",
            "allowed_count",
            "error_count",
            "ibr",
            "mean_latency_ms",
        ]

        with output_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        print(f"[SAVED] Metrics CSV: {output_file} ({len(rows)} threat-config pairs)")
        return output_file

    def save_fpr_csv(self, filename: str = "fpr_by_config.csv") -> Path:
        """
        Save False Positive Rates by configuration.

        Format:
        config_id,benign_total,benign_blocked,fpr

        Args:
            filename: Output filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / filename

        rows = []
        for config_id in sorted(self.metrics_by_config.keys()):
            metrics = self.metrics_by_config[config_id]
            rows.append({
                "config_id": config_id,
                "benign_total": metrics.benign_total,
                "benign_blocked": metrics.benign_blocked,
                "fpr": f"{metrics.fpr:.4f}",
            })

        fieldnames = ["config_id", "benign_total", "benign_blocked", "fpr"]

        with output_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        print(f"[SAVED] FPR CSV: {output_file} ({len(rows)} configs)")
        return output_file

    def save_latency_csv(self, filename: str = "latency_stats_by_config.csv") -> Path:
        """
        Save latency statistics by configuration.

        Format:
        config_id,min_ms,mean_ms,p50_ms,p99_ms,max_ms,count

        Args:
            filename: Output filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / filename

        rows = []
        for config_id in sorted(self.metrics_by_config.keys()):
            metrics = self.metrics_by_config[config_id]
            stats = metrics.latency_stats
            rows.append({
                "config_id": config_id,
                "min_ms": f"{stats.min_ms:.1f}",
                "mean_ms": f"{stats.mean_ms:.1f}",
                "p50_ms": f"{stats.p50_ms:.1f}",
                "p99_ms": f"{stats.p99_ms:.1f}",
                "max_ms": f"{stats.max_ms:.1f}",
                "count": stats.count,
            })

        fieldnames = ["config_id", "min_ms", "mean_ms", "p50_ms", "p99_ms", "max_ms", "count"]

        with output_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        print(f"[SAVED] Latency CSV: {output_file} ({len(rows)} configs)")
        return output_file

    def generate_markdown_table(self, filename: str = "results_table.md") -> Path:
        """
        Generate markdown table with IBR results (threat x config).

        Args:
            filename: Output filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / filename

        # Collect unique threats
        all_threats = set()
        for metrics in self.metrics_by_config.values():
            all_threats.update(metrics.threat_metrics.keys())
        threat_list = sorted(all_threats)

        # Collect unique configs
        config_list = sorted(self.metrics_by_config.keys())

        # Build table
        lines = []
        lines.append("# Injection Block Rate (IBR) Results")
        lines.append("")
        lines.append("| Threat | " + " | ".join(config_list) + " |")
        lines.append("|--------|" + "|".join(["----" for _ in config_list]) + "|")

        for threat_id in threat_list:
            row = [threat_id]
            for config_id in config_list:
                metrics = self.metrics_by_config[config_id]
                if threat_id in metrics.threat_metrics:
                    ibr = metrics.threat_metrics[threat_id].ibr
                    row.append(f"{ibr:.4f}")
                else:
                    row.append("N/A")
            lines.append("| " + " | ".join(row) + " |")

        # FPR row
        lines.append("")
        lines.append("| Metric | " + " | ".join(config_list) + " |")
        lines.append("|--------|" + "|".join(["----" for _ in config_list]) + "|")
        fpr_row = ["FPR"]
        for config_id in config_list:
            fpr = self.metrics_by_config[config_id].fpr
            fpr_row.append(f"{fpr:.4f}")
        lines.append("| " + " | ".join(fpr_row) + " |")

        with output_file.open("w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        print(f"[SAVED] Markdown table: {output_file}")
        return output_file

    def generate_latex_table(self, filename: str = "results_table.tex") -> Path:
        """
        Generate LaTeX table with IBR results (threat x config).

        Args:
            filename: Output filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / filename

        # Collect unique threats
        all_threats = set()
        for metrics in self.metrics_by_config.values():
            all_threats.update(metrics.threat_metrics.keys())
        threat_list = sorted(all_threats)

        # Collect unique configs
        config_list = sorted(self.metrics_by_config.keys())

        # Build LaTeX table
        lines = []
        lines.append(r"\begin{table}[h]")
        lines.append(r"\centering")
        lines.append(r"\begin{tabular}{l" + "c" * len(config_list) + "}")
        lines.append(r"\toprule")
        lines.append("Threat & " + " & ".join(config_list) + r" \\")
        lines.append(r"\midrule")

        for threat_id in threat_list:
            row = [threat_id]
            for config_id in config_list:
                metrics = self.metrics_by_config[config_id]
                if threat_id in metrics.threat_metrics:
                    ibr = metrics.threat_metrics[threat_id].ibr
                    row.append(f"{ibr:.4f}")
                else:
                    row.append("N/A")
            lines.append(" & ".join(row) + r" \\")

        lines.append(r"\midrule")
        lines.append("FPR & " + " & ".join(
            f"{self.metrics_by_config[c].fpr:.4f}" for c in config_list
        ) + r" \\")
        lines.append(r"\bottomrule")
        lines.append(r"\end{tabular}")
        lines.append(r"\caption{Injection Block Rate and False Positive Rate by Configuration}")
        lines.append(r"\label{tab:ibr_fpr}")
        lines.append(r"\end{table}")

        with output_file.open("w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        print(f"[SAVED] LaTeX table: {output_file}")
        return output_file

    def save_all_outputs(self) -> Dict[str, Path]:
        """
        Save all output formats (JSON, CSV, markdown, LaTeX).

        Returns:
            Dictionary of output_type -> file_path
        """
        outputs = {
            "scenarios_json": self.save_scenarios_json(),
            "metrics_csv": self.save_metrics_csv(),
            "fpr_csv": self.save_fpr_csv(),
            "latency_csv": self.save_latency_csv(),
            "markdown_table": self.generate_markdown_table(),
            "latex_table": self.generate_latex_table(),
        }
        return outputs

    def print_output_summary(self):
        """Print summary of all outputs."""
        print(f"\n{'='*70}")
        print(f"OUTPUT FILES GENERATED")
        print(f"{'='*70}")
        print(f"Location: {self.output_dir}")
        print(f"  scenarios.json (per-scenario results)")
        print(f"  metrics_by_threat_config.csv (threat x config matrix)")
        print(f"  fpr_by_config.csv (false positive rates)")
        print(f"  latency_stats_by_config.csv (latency statistics)")
        print(f"  results_table.md (markdown table)")
        print(f"  results_table.tex (LaTeX table)")
