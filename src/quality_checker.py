
"""
AURA Core Quality Checker.

Integrates dataset validation, reference-based quality
metrics, annotation evaluation, and human review flags.

Automated findings are separated from human judgments
and benchmark expectations.
"""

import argparse
import json
import sys

from collections import Counter
from pathlib import Path
from typing import Any

from .dataset_validator import (
    DatasetValidator,
    LLM_DATASET_PATH,
    ANNOTATION_DATASET_PATH,
    load_csv,
    load_json,
)

from .metrics import (
    text_quality_metrics,
    ner_metrics,
    bounding_box_iou,
    mask_iou,
    percentage_agreement,
    cohens_kappa,
    preference_match,
    exact_match,
    missing_required_fields,
)


class QualityChecker:
    """Core evaluation engine for AURA."""

    def __init__(self) -> None:
        self.validator = DatasetValidator()

    @staticmethod
    def create_finding(
        category: str,
        severity: str,
        message: str,
    ) -> dict[str, str]:
        """Create a structured automated finding."""

        return {
            "category": category,
            "severity": severity,
            "message": message,
            "source": "automated_check",
        }

    @staticmethod
    def create_result(
        record: dict[str, Any],
    ) -> dict[str, Any]:
        """Initialize an evaluation result."""

        return {
            "record_id": record.get(
                "record_id", "UNKNOWN"
            ),
            "task_type": record.get(
                "task_type", "unknown"
            ),
            "language": record.get(
                "language", "und"
            ),
            "metrics": {},
            "findings": [],
            "review_required": False,
            "review_reasons": [],
            "disposition": "REVIEW_REQUIRED",
        }

    @staticmethod
    def require_review(
        result: dict[str, Any],
        reason: str,
    ) -> None:
        """Flag a record for human review."""

        result["review_required"] = True

        result["review_reasons"].append(reason)

    @staticmethod
    def finalize_result(
        result: dict[str, Any],
    ) -> dict[str, Any]:
        """Assign a conservative preliminary disposition."""

        severities = {
            finding["severity"]
            for finding in result["findings"]
        }

        if severities.intersection(
            {"CRITICAL", "MAJOR"}
        ):
            result["disposition"] = "FAIL"

        elif result["review_required"]:
            result["disposition"] = "REVIEW_REQUIRED"

        elif result["findings"]:
            result["disposition"] = "REVIEW_REQUIRED"

        else:
            result["disposition"] = "PASS"

        return result

    def evaluate_llm_record(
        self,
        record: dict[str, Any],
    ) -> dict[str, Any]:
        """Perform basic automated LLM response checks."""

        result = self.create_result(record)

        prompt = record.get("prompt", "")
        response = record.get("response", "")
        reference = record.get("reference", "")

        result["metrics"] = {
            "prompt_characters": len(prompt),
            "response_characters": len(response),
            "response_words": len(response.split()),
            "response_empty": not bool(
                response.strip()
            ),
        }

        if not response.strip():
            result["findings"].append(
                self.create_finding(
                    "EMPTY_RESPONSE",
                    "MAJOR",
                    "The model returned an empty response.",
                )
            )

        if reference.strip():

            result["metrics"]["reference_comparison"] = (
                text_quality_metrics(
                    reference,
                    response,
                )
            )

        self.require_review(
            result,
            "Factual accuracy, instruction following, "
            "relevance, coherence, completeness, safety "
            "and linguistic quality require contextual review.",
        )

        return self.finalize_result(result)

    def evaluate_text_annotation(
        self,
        reference: str,
        annotation: str,
        config: dict[str, Any],
    ) -> dict[str, Any]:
        """Calculate OCR and transcription metrics."""

        return text_quality_metrics(
            reference,
            annotation,
            normalization=config.get(
                "text_normalization", "NFC"
            ),
            case_sensitive=config.get(
                "case_sensitive", True
            ),
        )

    def evaluate_annotation_record(
        self,
        record: dict[str, Any],
        config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Evaluate a supported annotation task."""

        config = config or {}

        result = self.create_result(record)

        task = record.get("task_type")
        reference = record.get("reference")
        annotation = record.get("annotation")

        metrics = result["metrics"]
        findings = result["findings"]

        try:

            if task == "text_classification":

                metrics["label_match"] = exact_match(
                    reference,
                    annotation,
                )

                allowed_labels = record.get(
                    "allowed_labels"
                )

                if (
                    allowed_labels is not None
                    and annotation not in allowed_labels
                ):
                    findings.append(
                        self.create_finding(
                            "INVALID_LABEL",
                            "MAJOR",
                            "Annotation uses an unsupported label.",
                        )
                    )

                if not metrics["label_match"]:
                    findings.append(
                        self.create_finding(
                            "LABEL_MISMATCH",
                            "MAJOR",
                            "Annotation differs from reference label.",
                        )
                    )

            elif task == "named_entity_recognition":

                metrics.update(
                    ner_metrics(
                        reference,
                        annotation,
                    )
                )

                if (
                    metrics["false_positives"] > 0
                    or metrics["false_negatives"] > 0
                ):
                    findings.append(
                        self.create_finding(
                            "ENTITY_MISMATCH",
                            "MAJOR",
                            "Missing or incorrect entity annotations.",
                        )
                    )

                self.require_review(
                    result,
                    "Entity offsets and labels should also "
                    "be checked against the source text.",
                )

            elif task == "ocr":

                metrics.update(
                    self.evaluate_text_annotation(
                        reference,
                        annotation,
                        config,
                    )
                )

                if metrics["cer"] is None:
                    self.require_review(
                        result,
                        "Character error rate is undefined.",
                    )

                if not metrics["exact_match"]:

                    if config.get(
                        "ocr_exact_match_required", True
                    ):
                        findings.append(
                            self.create_finding(
                                "OCR_TEXT_MISMATCH",
                                "MAJOR",
                                "OCR text differs from reference.",
                            )
                        )

                    else:
                        self.require_review(
                            result,
                            "OCR differences require tolerance "
                            "or severity assessment.",
                        )

            elif task == "audio_transcription":

                metrics.update(
                    self.evaluate_text_annotation(
                        reference,
                        annotation,
                        config,
                    )
                )

                if not metrics["exact_match"]:
                    self.require_review(
                        result,
                        "Transcription differs from reference.",
                    )

                if (
                    metrics["cer"] is None
                    or metrics["wer"] is None
                ):
                    self.require_review(
                        result,
                        "A transcription error rate is undefined.",
                    )

                self.require_review(
                    result,
                    "Audio fidelity, speaker attribution, "
                    "overlap and non-speech events require "
                    "source-audio verification.",
                )

            elif task == "image_bounding_box":

                metrics["iou"] = bounding_box_iou(
                    reference,
                    annotation,
                )

                threshold = config.get(
                    "iou_threshold", 0.5
                )

                if metrics["iou"] < threshold:
                    findings.append(
                        self.create_finding(
                            "LOW_BOUNDING_BOX_IOU",
                            "MAJOR",
                            "Bounding box IoU is below threshold.",
                        )
                    )

            elif task == "image_segmentation":

                metrics["iou"] = mask_iou(
                    reference,
                    annotation,
                )

                threshold = config.get(
                    "iou_threshold", 0.5
                )

                if metrics["iou"] is None:

                    self.require_review(
                        result,
                        "Mask IoU is undefined for empty masks.",
                    )

                elif metrics["iou"] < threshold:

                    findings.append(
                        self.create_finding(
                            "LOW_MASK_IOU",
                            "MAJOR",
                            "Segmentation IoU is below threshold.",
                        )
                    )

            elif task == "rlhf_preference":

                metrics["preference_match"] = (
                    preference_match(
                        reference,
                        annotation,
                    )
                )

                if not metrics["preference_match"]:
                    self.require_review(
                        result,
                        "Selected preference differs "
                        "from the reference preference.",
                    )

                self.require_review(
                    result,
                    "Preference quality and justification "
                    "require contextual human evaluation.",
                )

            elif task == "annotator_agreement":

                metrics["agreement"] = (
                    percentage_agreement(
                        reference,
                        annotation,
                    )
                )

                metrics["cohens_kappa"] = (
                    cohens_kappa(
                        reference,
                        annotation,
                    )
                )

                threshold = config.get(
                    "agreement_threshold", 0.8
                )

                if metrics["agreement"] < threshold:
                    findings.append(
                        self.create_finding(
                            "LOW_ANNOTATOR_AGREEMENT",
                            "MAJOR",
                            "Agreement is below configured threshold.",
                        )
                    )

                if metrics["cohens_kappa"] is None:
                    self.require_review(
                        result,
                        "Cohen's Kappa is undefined.",
                    )

            elif task == "data_validation":

                if (
                    isinstance(reference, dict)
                    and isinstance(annotation, dict)
                    and isinstance(
                        reference.get("required_fields"),
                        list,
                    )
                ):

                    missing = missing_required_fields(
                        annotation,
                        reference["required_fields"],
                    )

                    metrics["missing_fields"] = len(
                        missing
                    )

                    metrics["required_fields_present"] = (
                        not missing
                    )

                    if missing:
                        findings.append(
                            self.create_finding(
                                "MISSING_REQUIRED_FIELDS",
                                "MAJOR",
                                f"Missing fields: {missing}",
                            )
                        )

                    self.require_review(
                        result,
                        "Required-field checking does not "
                        "establish full schema validity.",
                    )

                else:
                    self.require_review(
                        result,
                        "Unsupported data validation structure.",
                    )

            else:

                self.require_review(
                    result,
                    f"Unsupported task type: {task}",
                )

        except (
            TypeError,
            ValueError,
            KeyError,
            IndexError,
            AttributeError,
            ArithmeticError,
        ) as exc:

            self.require_review(
                result,
                f"Metric calculation could not complete: {exc}",
            )

        return self.finalize_result(result)

    @staticmethod
    def summarize_results(
        results: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Generate aggregate evaluation statistics."""

        dispositions = Counter(
            result["disposition"]
            for result in results
        )

        task_distribution = Counter(
            result["task_type"]
            for result in results
        )

        severity_distribution = Counter(
            finding["severity"]
            for result in results
            for finding in result["findings"]
        )

        finding_distribution = Counter(
            finding["category"]
            for result in results
            for finding in result["findings"]
        )

        total = len(results)

        passed = dispositions.get("PASS", 0)
        failed = dispositions.get("FAIL", 0)

        pending = dispositions.get(
            "REVIEW_REQUIRED", 0
        )

        return {
            "total_records": total,
            "passed": passed,
            "failed": failed,
            "pending_disposition": pending,
            "review_required": sum(
                bool(result["review_required"])
                for result in results
            ),
            "pass_rate": (
                round(passed / total * 100, 2)
                if total else None
            ),
            "task_distribution": dict(
                task_distribution
            ),
            "severity_distribution": dict(
                severity_distribution
            ),
            "finding_distribution": dict(
                finding_distribution
            ),
        }

    def evaluate_llm_dataset(
        self,
        path: Path = LLM_DATASET_PATH,
    ) -> dict[str, Any]:
        """Validate and evaluate an LLM dataset."""

        validation = (
            self.validator.validate_llm_dataset(path)
        )

        if not validation["valid"]:
            return {
                "dataset": Path(path).name,
                "status": "INVALID_DATASET",
                "validation": validation,
                "summary": None,
                "results": [],
            }

        records = load_csv(path)

        results = [
            self.evaluate_llm_record(record)
            for record in records
        ]

        return {
            "dataset": Path(path).name,
            "status": "EVALUATED",
            "validation": validation,
            "summary": self.summarize_results(
                results
            ),
            "results": results,
        }

    def evaluate_annotation_dataset(
        self,
        path: Path = ANNOTATION_DATASET_PATH,
    ) -> dict[str, Any]:
        """Validate and evaluate annotation records."""

        validation = (
            self.validator.validate_annotation_dataset(
                path
            )
        )

        if not validation["valid"]:
            return {
                "dataset": Path(path).name,
                "status": "INVALID_DATASET",
                "validation": validation,
                "summary": None,
                "results": [],
            }

        data = load_json(path)

        config = data["metadata"].get(
            "evaluation_config", {}
        )

        results = [
            self.evaluate_annotation_record(
                record,
                config,
            )
            for record in data["records"]
        ]

        return {
            "dataset": Path(path).name,
            "status": "EVALUATED",
            "validation": validation,
            "summary": self.summarize_results(
                results
            ),
            "results": results,
        }

    def evaluate_all(self) -> dict[str, Any]:
        """Evaluate both default AURA datasets."""

        datasets = [
            self.evaluate_llm_dataset(),
            self.evaluate_annotation_dataset(),
        ]

        all_results = [
            result
            for dataset in datasets
            for result in dataset["results"]
        ]

        valid = all(
            dataset["validation"]["valid"]
            for dataset in datasets
        )

        return {
            "project": "AURA",
            "engine": "Core Quality Checker",
            "status": (
                "EVALUATED"
                if valid
                else "VALIDATION_FAILED"
            ),
            "total_datasets": len(datasets),
            "summary": self.summarize_results(
                all_results
            ),
            "datasets": datasets,
        }


def main() -> int:
    """Command-line interface."""

    parser = argparse.ArgumentParser(
        description="AURA Core Quality Checker"
    )

    parser.add_argument(
        "--dataset",
        choices=["all", "llm", "annotation"],
        default="all",
        help="Select a dataset for evaluation.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        help="Optional JSON output path.",
    )

    args = parser.parse_args()

    try:

        checker = QualityChecker()

        if args.dataset == "llm":

            result = checker.evaluate_llm_dataset()

        elif args.dataset == "annotation":

            result = (
                checker.evaluate_annotation_dataset()
            )

        else:

            result = checker.evaluate_all()

        output = json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )

        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(
                errors="backslashreplace"
            )

        print(output)

        if args.output:

            args.output.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            args.output.write_text(
                output + "\n",
                encoding="utf-8",
            )

        if result["status"] in {
            "INVALID_DATASET",
            "VALIDATION_FAILED",
        }:
            return 1

        return 0

    except Exception as exc:

        print(
            f"AURA evaluation failed: {exc}",
            file=sys.stderr,
        )

        return 2


if __name__ == "__main__":
    sys.exit(main())
