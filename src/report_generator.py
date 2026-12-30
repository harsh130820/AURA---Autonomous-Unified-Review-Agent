
"""
AURA Automated Quality Report Generator.

Generates Markdown and JSON quality audit reports
from automated evaluation results and optional
human evaluation ratings.

Python 3.10+
"""

import argparse
import json
import sys

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .quality_checker import QualityChecker
from .scoring_engine import ScoringEngine


PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"


class ReportGenerator:
    """Generate structured AURA quality audit reports."""

    def __init__(self) -> None:
        self.scoring_engine = ScoringEngine()

    @staticmethod
    def timestamp() -> str:
        """Return a UTC report generation timestamp."""

        return datetime.now(
            timezone.utc
        ).isoformat(timespec="seconds")

    @staticmethod
    def format_value(value: Any) -> str:
        """Format values for safe Markdown table cells."""

        if value is None:
            return "N/A"

        if isinstance(value, (dict, list)):
            value = json.dumps(
                value,
                ensure_ascii=False,
                allow_nan=False,
            )

        text = str(value)

        text = (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("|", "&#124;")
            .replace("`", "&#96;")
            .replace("[", "&#91;")
            .replace("]", "&#93;")
            .replace("\r", " ")
            .replace("\n", " ")
        )

        return text

    @staticmethod
    def collect_records(
        evaluation: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Extract records and preserve dataset identity."""

        records = []
        seen = set()

        for dataset in evaluation.get("datasets", []):

            dataset_name = dataset["dataset"]

            for result in dataset.get("results", []):

                record = dict(result)
                record["dataset"] = dataset_name

                key = (
                    dataset_name,
                    record["record_id"],
                )

                if key in seen:
                    raise ValueError(
                        f"Duplicate evaluation record: {key}"
                    )

                seen.add(key)
                records.append(record)

        return records

    def apply_human_ratings(
        self,
        records: list[dict[str, Any]],
        human_ratings: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Attach weighted human evaluation results."""

        rating_index = {}

        for entry in human_ratings:

            key = (
                entry["dataset"],
                entry["record_id"],
            )

            if key in rating_index:
                raise ValueError(
                    f"Duplicate human rating: {key}"
                )

            rating_index[key] = entry

        available_keys = {
            (
                record["dataset"],
                record["record_id"],
            )
            for record in records
        }

        unknown = set(rating_index) - available_keys

        if unknown:
            raise ValueError(
                f"Ratings reference unknown records: {unknown}"
            )

        scored_records = []

        for record in records:

            enriched = dict(record)

            key = (
                record["dataset"],
                record["record_id"],
            )

            entry = rating_index.get(key)

            enriched["human_evaluation"] = None

            enriched["final_disposition"] = (
                record["disposition"]
            )

            if entry is not None:

                human_findings = entry.get(
                    "findings", []
                )

                findings = (
                    list(record.get("findings", []))
                    + list(human_findings)
                )

                scoring = self.scoring_engine.evaluate(
                    ratings=entry["ratings"],
                    findings=findings,
                    review_required=bool(
                        record.get("review_required", False)
                        or entry.get("review_required", False)
                    ),
                )

                enriched["human_evaluation"] = scoring

                enriched["findings"] = findings

                enriched["final_disposition"] = (
                    "FAIL"
                    if record["disposition"] == "FAIL"
                    else scoring["disposition"]
                )

            scored_records.append(enriched)

        return scored_records

    @staticmethod
    def build_summary(
        records: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Calculate aggregate quality statistics."""

        total = len(records)

        dispositions = Counter(
            record["final_disposition"]
            for record in records
        )

        severities = Counter(
            str(
                finding.get("severity", "UNKNOWN")
            ).upper()
            for record in records
            for finding in record.get("findings", [])
        )

        categories = Counter(
            finding.get("category", "UNKNOWN")
            for record in records
            for finding in record.get("findings", [])
        )

        completed_scores = [
            record["human_evaluation"]["score"]
            for record in records
            if record.get("human_evaluation") is not None
            and record["human_evaluation"]["score"] is not None
        ]

        passed = dispositions.get("PASS", 0)
        failed = dispositions.get("FAIL", 0)

        pending = dispositions.get(
            "REVIEW_REQUIRED", 0
        )

        return {
            "total_records": total,
            "passed": passed,
            "failed": failed,
            "pending_review": pending,
            "pass_rate": (
                round(passed / total * 100, 2)
                if total else None
            ),
            "failure_rate": (
                round(failed / total * 100, 2)
                if total else None
            ),
            "total_findings": sum(
                severities.values()
            ),
            "severity_distribution": dict(
                severities
            ),
            "error_distribution": dict(
                categories
            ),
            "human_scored_records": len(
                completed_scores
            ),
            "average_human_quality_score": (
                round(
                    sum(completed_scores)
                    / len(completed_scores),
                    2,
                )
                if completed_scores else None
            ),
        }

    @staticmethod
    def build_task_summary(
        records: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Aggregate results by evaluation task."""

        groups = defaultdict(list)

        for record in records:

            task = record.get(
                "task_type", "unknown"
            )

            groups[task].append(record)

        task_summary = {}

        for task, items in sorted(groups.items()):

            counts = Counter(
                item["final_disposition"]
                for item in items
            )

            total = len(items)

            task_summary[task] = {
                "total": total,
                "passed": counts.get("PASS", 0),
                "failed": counts.get("FAIL", 0),
                "pending_review": counts.get(
                    "REVIEW_REQUIRED", 0
                ),
                "pass_rate": round(
                    counts.get("PASS", 0)
                    / total * 100,
                    2,
                ),
            }

        return task_summary

    @staticmethod
    def build_recommendations(
        summary: dict[str, Any],
        validation_failed: bool = False,
    ) -> list[str]:
        """Generate evidence-based recommendations."""

        recommendations = []

        if validation_failed:
            recommendations.append(
                "Resolve dataset validation errors "
                "before interpreting aggregate results."
            )

        severity = summary[
            "severity_distribution"
        ]

        if severity.get("CRITICAL", 0):
            recommendations.append(
                "Prioritize critical findings and "
                "perform immediate expert review."
            )

        if severity.get("MAJOR", 0):
            recommendations.append(
                "Investigate major errors and correct "
                "affected records before acceptance."
            )

        if severity.get("MINOR", 0):
            recommendations.append(
                "Review recurring minor issues and "
                "improve annotation guidelines."
            )

        if summary["pending_review"]:
            recommendations.append(
                "Complete pending contextual and "
                "human quality evaluations."
            )

        if (
            summary["human_scored_records"]
            < summary["total_records"]
        ):
            recommendations.append(
                "Collect applicable human evaluation "
                "ratings before drawing conclusions "
                "from weighted quality scores."
            )

        if summary["error_distribution"]:

            top_error = max(
                summary["error_distribution"],
                key=summary[
                    "error_distribution"
                ].get,
            )

            recommendations.append(
                f"Investigate the most frequent "
                f"recorded error category: {top_error}."
            )

        if not recommendations:
            recommendations.append(
                "Continue periodic sampling and "
                "independent quality verification."
            )

        return recommendations

    def generate(
        self,
        evaluation: dict[str, Any],
        human_ratings: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Build the complete structured report."""

        records = self.collect_records(
            evaluation
        )

        records = self.apply_human_ratings(
            records,
            human_ratings or [],
        )

        summary = self.build_summary(records)

        validation_failed = (
            evaluation.get("status") != "EVALUATED"
        )

        dataset_validation = [
            {
                "dataset": dataset["dataset"],
                "status": dataset["status"],
                "validation": dataset["validation"],
            }
            for dataset in evaluation.get(
                "datasets", []
            )
        ]

        return {
            "project": "AURA",
            "report_type": "AI Quality Audit",
            "generated_at": self.timestamp(),
            "evaluation_status": evaluation.get(
                "status", "UNKNOWN"
            ),
            "report_status": (
                "PARTIAL_OR_INVALID"
                if validation_failed
                else "NO_RECORDS"
                if not records
                else "GENERATED"
            ),
            "summary": summary,
            "task_summary": self.build_task_summary(
                records
            ),
            "dataset_validation": dataset_validation,
            "recommendations": (
                self.build_recommendations(
                    summary,
                    validation_failed,
                )
            ),
            "records": records,
            "limitations": [
                "Automated checks do not establish "
                "complete factual or semantic accuracy.",
                "Weighted scores depend on supplied "
                "human ratings.",
                "Pending judgments are not treated "
                "as successful evaluations.",
                "Results depend on dataset quality "
                "and reference reliability.",
                "Synthetic demonstrations do not "
                "establish commercial performance.",
            ],
        }

    def to_markdown(
        self,
        report: dict[str, Any],
    ) -> str:
        """Convert structured results to Markdown."""

        fmt = self.format_value
        summary = report["summary"]

        lines = [
            "# AURA — AI Quality Audit Report",
            "",
            "**Autonomous Unified Review Agent**",
            "",
            f"Generated: {fmt(report['generated_at'])}",
            "",
            f"Report status: {fmt(report['report_status'])}",
            "",
            "## 1. Executive Summary",
            "",
            "| Metric | Result |",
            "|---|---:|",
        ]

        for key, label in [
            ("total_records", "Total records"),
            ("passed", "Passed"),
            ("failed", "Failed"),
            ("pending_review", "Pending review"),
            ("pass_rate", "Pass rate (%)"),
            ("failure_rate", "Failure rate (%)"),
            ("total_findings", "Total findings"),
            ("human_scored_records", "Human-scored records"),
            (
                "average_human_quality_score",
                "Average human quality score (/100)",
            ),
        ]:
            lines.append(
                f"| {label} | {fmt(summary[key])} |"
            )

        lines.extend([
            "",
            "Pass rate reflects recorded dispositions, "
            "not independently verified model accuracy.",
            "",
            "## 2. Dataset Validation",
            "",
            "| Dataset | Status |",
            "|---|---|",
        ])

        for dataset in report["dataset_validation"]:

            lines.append(
                f"| {fmt(dataset['dataset'])} "
                f"| {fmt(dataset['status'])} |"
            )

        lines.extend([
            "",
            "## 3. Task-wise Quality Analysis",
            "",
            "| Task | Total | Pass | Fail | Pending | Pass % |",
            "|---|---:|---:|---:|---:|---:|",
        ])

        for task, stats in report[
            "task_summary"
        ].items():

            lines.append(
                f"| {fmt(task)} "
                f"| {stats['total']} "
                f"| {stats['passed']} "
                f"| {stats['failed']} "
                f"| {stats['pending_review']} "
                f"| {stats['pass_rate']} |"
            )

        lines.extend([
            "",
            "## 4. Error Severity Distribution",
            "",
            "| Severity | Count |",
            "|---|---:|",
        ])

        for severity, count in sorted(
            summary["severity_distribution"].items()
        ):

            lines.append(
                f"| {fmt(severity)} | {count} |"
            )

        lines.extend([
            "",
            "## 5. Error Category Distribution",
            "",
            "| Error category | Count |",
            "|---|---:|",
        ])

        for category, count in sorted(
            summary["error_distribution"].items(),
            key=lambda item: (-item[1], item[0]),
        ):

            lines.append(
                f"| {fmt(category)} | {count} |"
            )

        lines.extend([
            "",
            "## 6. Record-level Evaluation",
            "",
            "| Dataset | Record | Task | Disposition | Score |",
            "|---|---|---|---|---:|",
        ])

        for record in report["records"]:

            scoring = record.get(
                "human_evaluation"
            )

            score = (
                scoring.get("score")
                if scoring else None
            )

            lines.append(
                f"| {fmt(record['dataset'])} "
                f"| {fmt(record['record_id'])} "
                f"| {fmt(record['task_type'])} "
                f"| {fmt(record['final_disposition'])} "
                f"| {fmt(score)} |"
            )

        lines.extend([
            "",
            "## 7. Detailed Findings and Metrics",
            "",
        ])

        for record in report["records"]:

            lines.append(
                f"### {fmt(record['dataset'])} / "
                f"{fmt(record['record_id'])}"
            )

            lines.append("")

            lines.append(
                f"Disposition: "
                f"{fmt(record['final_disposition'])}"
            )

            lines.append("")

            for name, value in record.get(
                "metrics", {}
            ).items():

                lines.append(
                    f"- {fmt(name)}: {fmt(value)}"
                )

            for finding in record.get(
                "findings", []
            ):

                lines.append(
                    f"- Finding: "
                    f"{fmt(finding.get('severity'))} — "
                    f"{fmt(finding.get('category'))}: "
                    f"{fmt(finding.get('message'))}"
                )

            for reason in record.get(
                "review_reasons", []
            ):

                lines.append(
                    f"- Human review: {fmt(reason)}"
                )

            lines.append("")

        lines.extend([
            "## 8. Improvement Recommendations",
            "",
        ])

        for recommendation in report[
            "recommendations"
        ]:

            lines.append(
                f"- {fmt(recommendation)}"
            )

        lines.extend([
            "",
            "## 9. Limitations",
            "",
        ])

        for limitation in report["limitations"]:

            lines.append(
                f"- {fmt(limitation)}"
            )

        lines.extend([
            "",
            "---",
            "",
            "*Generated by AURA Automated Report Generator.*",
            "",
        ])

        return "\n".join(lines)

    def save(
        self,
        report: dict[str, Any],
        output_dir: Path = REPORTS_DIR,
    ) -> dict[str, str]:
        """Export Markdown and JSON reports."""

        output_dir = Path(output_dir)

        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        markdown_path = (
            output_dir / "quality_report.md"
        )

        json_path = (
            output_dir / "quality_report.json"
        )

        json_content = json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )

        markdown_content = self.to_markdown(
            report
        )

        markdown_path.write_text(
            markdown_content,
            encoding="utf-8",
        )

        json_path.write_text(
            json_content + "\n",
            encoding="utf-8",
        )

        return {
            "markdown": str(markdown_path),
            "json": str(json_path),
        }


def main() -> int:
    """Command-line report generation."""

    parser = argparse.ArgumentParser(
        description="AURA Automated Report Generator"
    )

    parser.add_argument(
        "--ratings",
        type=Path,
        help="Optional JSON human ratings file.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPORTS_DIR,
        help="Directory for generated reports.",
    )

    args = parser.parse_args()

    try:

        checker = QualityChecker()

        evaluation = checker.evaluate_all()

        human_ratings = []

        if args.ratings:

            human_ratings = json.loads(
                args.ratings.read_text(
                    encoding="utf-8"
                )
            )

            if not isinstance(human_ratings, list):
                raise ValueError(
                    "Human ratings must be a JSON list."
                )

        generator = ReportGenerator()

        report = generator.generate(
            evaluation,
            human_ratings,
        )

        paths = generator.save(
            report,
            args.output_dir,
        )

        print(
            json.dumps(
                {
                    "status": report["report_status"],
                    "summary": report["summary"],
                    "generated_files": paths,
                },
                indent=2,
                ensure_ascii=True,
                allow_nan=False,
            )
        )

        return (
            0
            if report["report_status"] == "GENERATED"
            else 1
        )

    except Exception as exc:

        print(
            f"AURA report generation failed: {exc}",
            file=sys.stderr,
        )

        return 2


if __name__ == "__main__":
    sys.exit(main())
