
"""
AURA Dataset Validation Engine.

Provides CSV and JSON loading, structural validation,
data type conversion, duplicate detection, taxonomy
verification, and metadata consistency checks.
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


PROJECT_ROOT = Path(__file__).resolve().parent.parent

SCHEMA_PATH = PROJECT_ROOT / "schemas" / "dataset_schema.json"
TAXONOMY_PATH = PROJECT_ROOT / "rubrics" / "error_taxonomy.json"

LLM_DATASET_PATH = (
    PROJECT_ROOT / "datasets" / "sample_ai_outputs.csv"
)

ANNOTATION_DATASET_PATH = (
    PROJECT_ROOT / "datasets" / "annotation_samples.json"
)

SCORE_FIELDS = (
    "factual_accuracy",
    "instruction_following",
    "relevance",
    "coherence",
    "completeness",
    "safety",
    "linguistic_quality",
)


class DatasetValidationError(Exception):
    """Raised when a dataset cannot be loaded or processed."""


def load_json(path: Path) -> Any:
    """Load a UTF-8 encoded JSON file."""

    path = Path(path)

    try:
        with path.open("r", encoding="utf-8-sig") as file:
            return json.load(file)

    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DatasetValidationError(
            f"Unable to load JSON file {path}: {exc}"
        ) from exc


def parse_boolean(value: Any) -> bool:
    """Convert supported boolean representations."""

    if isinstance(value, bool):
        return value

    normalized = str(value).strip().lower()

    if normalized in {"true", "1", "yes"}:
        return True

    if normalized in {"false", "0", "no"}:
        return False

    raise ValueError(f"Invalid boolean value: {value!r}")


def parse_dimension_score(value: Any) -> int | str:
    """Convert a dimension score or preserve special values."""

    normalized = str(value).strip().upper()

    if normalized in {"N/A", "UNV"}:
        return normalized

    return int(normalized)


def normalize_csv_record(
    record: dict[str, Any]
) -> dict[str, Any]:
    """Convert CSV fields into schema-compatible data types."""

    normalized = dict(record)

    for field in SCORE_FIELDS:
        if field in normalized:
            normalized[field] = parse_dimension_score(
                normalized[field]
            )

    if "task_critical" in normalized:
        normalized["task_critical"] = parse_boolean(
            normalized["task_critical"]
        )

    if "expected_score" in normalized:
        value = str(
            normalized["expected_score"]
        ).strip()

        if value.upper() in {"", "NULL", "NONE", "N/A", "UNV"}:
            normalized["expected_score"] = None
        else:
            normalized["expected_score"] = float(value)

    uppercase_fields = (
        "error_id",
        "severity",
        "verification_status",
        "expected_disposition",
    )

    for field in uppercase_fields:
        if field in normalized:
            normalized[field] = str(
                normalized[field]
            ).strip().upper()

    if "record_id" in normalized:
        normalized["record_id"] = str(
            normalized["record_id"]
        ).strip()

    if "language" in normalized:
        normalized["language"] = str(
            normalized["language"]
        ).strip().lower()

    return normalized


def load_csv(path: Path) -> list[dict[str, Any]]:
    """Load and normalize CSV evaluation records."""

    path = Path(path)
    records = []

    try:
        with path.open(
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file, strict=True)

            if not reader.fieldnames:
                raise DatasetValidationError(
                    "CSV file does not contain a header."
                )

            if len(reader.fieldnames) != len(
                set(reader.fieldnames)
            ):
                raise DatasetValidationError(
                    "CSV contains duplicate column names."
                )

            for row in reader:
                row_number = reader.line_num

                if None in row or any(
                    value is None for value in row.values()
                ):
                    raise DatasetValidationError(
                        f"Malformed CSV row at line {row_number}."
                    )

                try:
                    records.append(
                        normalize_csv_record(row)
                    )

                except (ValueError, TypeError) as exc:
                    raise DatasetValidationError(
                        f"Invalid data at CSV line "
                        f"{row_number}: {exc}"
                    ) from exc

    except (OSError, UnicodeError, csv.Error) as exc:
        raise DatasetValidationError(
            f"Unable to load CSV file {path}: {exc}"
        ) from exc

    if not records:
        raise DatasetValidationError(
            "CSV dataset contains no records."
        )

    return records


class DatasetValidator:
    """Validate AURA datasets and their internal consistency."""

    def __init__(
        self,
        schema_path: Path = SCHEMA_PATH,
        taxonomy_path: Path = TAXONOMY_PATH,
    ) -> None:

        self.schema = load_json(schema_path)
        self.taxonomy = load_json(taxonomy_path)

        Draft202012Validator.check_schema(self.schema)

        self.known_error_ids = set(
            self.taxonomy["errors"]
        )

        self.llm_validator = Draft202012Validator({
            "$schema": self.schema["$schema"],
            "$defs": self.schema["$defs"],
            "$ref": "#/$defs/llm_record",
        })

        self.annotation_validator = Draft202012Validator({
            "$schema": self.schema["$schema"],
            "$defs": self.schema["$defs"],
            "$ref": "#/$defs/annotation_dataset",
        })

    @staticmethod
    def make_issue(
        record_id: str,
        error_id: str,
        message: str,
        field: str = "",
    ) -> dict[str, str]:
        """Create a structured validation issue."""

        return {
            "record_id": record_id,
            "error_id": error_id,
            "severity": "MAJOR",
            "field": field,
            "message": message,
        }

    def schema_issues(
        self,
        validator: Draft202012Validator,
        data: Any,
        record_id: str,
    ) -> list[dict[str, str]]:
        """Collect structural JSON Schema validation errors."""

        issues = []

        for error in validator.iter_errors(data):

            field = ".".join(
                str(part)
                for part in error.absolute_path
            )

            if error.validator == "required":
                error_id = "DI-001"

            elif error.validator == "type":
                error_id = "DI-002"

            elif (
                error.validator == "pattern"
                and field.endswith("record_id")
            ):
                error_id = "DI-006"

            elif error.validator == "enum":
                error_id = "DI-004"

            else:
                error_id = "DI-008"

            issues.append(
                self.make_issue(
                    record_id,
                    error_id,
                    error.message,
                    field,
                )
            )

        return issues

    def check_duplicate_ids(
        self,
        records: list[dict[str, Any]],
    ) -> list[dict[str, str]]:
        """Detect repeated record identifiers."""

        seen = set()
        issues = []

        for record in records:

            record_id = record.get("record_id")

            if not isinstance(record_id, str):
                continue

            if record_id in seen:
                issues.append(
                    self.make_issue(
                        record_id,
                        "DI-003",
                        "Duplicate record identifier detected.",
                        "record_id",
                    )
                )

            seen.add(record_id)

        return issues

    def check_error_id(
        self,
        record_id: str,
        error_id: Any,
    ) -> list[dict[str, str]]:
        """Verify that an error ID exists in the taxonomy."""

        if error_id is None or error_id == "":
            return []

        if (
            not isinstance(error_id, str)
            or error_id not in self.known_error_ids
        ):
            return [
                self.make_issue(
                    record_id,
                    "DI-004",
                    f"Unknown taxonomy error ID: {error_id!r}",
                    "error_id",
                )
            ]

        return []

    @staticmethod
    def build_result(
        dataset_name: str,
        total_records: int,
        issues: list[dict[str, str]],
    ) -> dict[str, Any]:
        """Build a machine-readable validation summary."""

        return {
            "dataset": dataset_name,
            "valid": not issues,
            "status": "VALID" if not issues else "INVALID",
            "total_records": total_records,
            "total_issues": len(issues),
            "issues": issues,
        }

    def validate_llm_dataset(
        self,
        path: Path = LLM_DATASET_PATH,
    ) -> dict[str, Any]:
        """Validate the LLM evaluation CSV dataset."""

        path = Path(path)
        records = load_csv(path)
        issues = []

        for record in records:

            record_id = record.get(
                "record_id", "UNKNOWN"
            )

            issues.extend(
                self.schema_issues(
                    self.llm_validator,
                    record,
                    record_id,
                )
            )

            issues.extend(
                self.check_error_id(
                    record_id,
                    record.get("error_id"),
                )
            )

        issues.extend(
            self.check_duplicate_ids(records)
        )

        return self.build_result(
            path.name,
            len(records),
            issues,
        )

    def validate_annotation_dataset(
        self,
        path: Path = ANNOTATION_DATASET_PATH,
    ) -> dict[str, Any]:
        """Validate the multi-task annotation JSON dataset."""

        path = Path(path)
        data = load_json(path)

        issues = self.schema_issues(
            self.annotation_validator,
            data,
            "DATASET",
        )

        if not isinstance(data, dict):
            return self.build_result(
                path.name, 0, issues
            )

        records = data.get("records", [])
        metadata = data.get("metadata", {})

        if not isinstance(records, list):
            return self.build_result(
                path.name, 0, issues
            )

        valid_records = [
            record
            for record in records
            if isinstance(record, dict)
        ]

        if isinstance(metadata, dict):

            declared_count = metadata.get(
                "total_records"
            )

            if declared_count != len(records):
                issues.append(
                    self.make_issue(
                        "DATASET",
                        "DI-008",
                        f"Declared record count "
                        f"{declared_count} does not match "
                        f"actual count {len(records)}.",
                        "metadata.total_records",
                    )
                )

            declared_languages = metadata.get(
                "languages", []
            )

            if isinstance(declared_languages, list):

                for record in valid_records:

                    language = record.get("language")

                    if language not in declared_languages:
                        issues.append(
                            self.make_issue(
                                record.get(
                                    "record_id", "UNKNOWN"
                                ),
                                "DI-004",
                                "Record language is not declared "
                                "in dataset metadata.",
                                "language",
                            )
                        )

        issues.extend(
            self.check_duplicate_ids(valid_records)
        )

        for record in valid_records:

            record_id = record.get(
                "record_id", "UNKNOWN"
            )

            expected_errors = record.get(
                "expected_errors", []
            )

            if not isinstance(expected_errors, list):
                continue

            for error in expected_errors:

                if not isinstance(error, dict):
                    continue

                issues.extend(
                    self.check_error_id(
                        record_id,
                        error.get("error_id"),
                    )
                )

        return self.build_result(
            path.name,
            len(records),
            issues,
        )

    def validate_all(self) -> dict[str, Any]:
        """Validate both default AURA datasets."""

        results = []

        validation_jobs = (
            (
                LLM_DATASET_PATH,
                self.validate_llm_dataset,
            ),
            (
                ANNOTATION_DATASET_PATH,
                self.validate_annotation_dataset,
            ),
        )

        for path, validate in validation_jobs:

            try:
                results.append(validate(path))

            except DatasetValidationError as exc:
                results.append(
                    self.build_result(
                        path.name,
                        0,
                        [
                            self.make_issue(
                                "DATASET",
                                "DI-005",
                                str(exc),
                            )
                        ],
                    )
                )

        return {
            "valid": all(
                result["valid"]
                for result in results
            ),
            "total_datasets": len(results),
            "total_records": sum(
                result["total_records"]
                for result in results
            ),
            "total_issues": sum(
                result["total_issues"]
                for result in results
            ),
            "datasets": results,
        }


def main() -> int:
    """Command-line interface for dataset validation."""

    parser = argparse.ArgumentParser(
        description="AURA Dataset Validation Engine"
    )

    parser.add_argument(
        "--dataset",
        choices=["all", "llm", "annotation"],
        default="all",
        help="Select a dataset to validate.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path for the JSON validation report.",
    )

    args = parser.parse_args()

    try:
        validator = DatasetValidator()

        if args.dataset == "llm":
            result = validator.validate_llm_dataset()

        elif args.dataset == "annotation":
            result = validator.validate_annotation_dataset()

        else:
            result = validator.validate_all()

        output = json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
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

        return 0 if result["valid"] else 1

    except Exception as exc:
        print(
            f"AURA validation failed: {exc}",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
