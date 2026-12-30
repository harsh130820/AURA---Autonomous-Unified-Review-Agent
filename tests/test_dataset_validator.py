
"""
AURA Dataset Validation Engine Tests.

Tests file loading, data normalization, schema validation,
duplicate detection, taxonomy verification, metadata
consistency, and aggregate validation.

Run:
    python -m unittest tests.test_dataset_validator -v
"""

import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from jsonschema import Draft202012Validator

from src.dataset_validator import (
    DatasetValidator,
    DatasetValidationError,
    load_json,
    load_csv,
    parse_boolean,
    parse_dimension_score,
    normalize_csv_record,
)


class TestDatasetValidator(unittest.TestCase):
    """Automated tests for dataset validation."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.root = Path(self.temp_dir.name)

        schema = {
            "$schema": (
                "https://json-schema.org/draft/2020-12/schema"
            ),
            "$defs": {
                "llm_record": {
                    "type": "object",
                    "required": ["record_id"],
                    "properties": {
                        "record_id": {
                            "type": "string"
                        },
                        "language": {
                            "type": "string"
                        }
                    }
                },
                "annotation_dataset": {
                    "type": "object",
                    "required": ["metadata", "records"],
                    "properties": {
                        "metadata": {
                            "type": "object"
                        },
                        "records": {
                            "type": "array",
                            "items": {
                                "type": "object"
                            }
                        }
                    }
                }
            }
        }

        taxonomy = {
            "errors": {
                "DI-001": {},
                "DI-002": {},
                "DI-003": {},
                "DI-004": {},
                "DI-005": {},
                "DI-006": {},
                "DI-008": {}
            }
        }

        schema_path = self.write_json(
            "schema.json", schema
        )

        taxonomy_path = self.write_json(
            "taxonomy.json", taxonomy
        )

        self.validator = DatasetValidator(
            schema_path=schema_path,
            taxonomy_path=taxonomy_path,
        )

    def write_json(self, filename, data):
        path = self.root / filename

        path.write_text(
            json.dumps(data, ensure_ascii=False),
            encoding="utf-8",
        )

        return path

    def write_csv(self, filename, content):
        path = self.root / filename

        path.write_text(
            content,
            encoding="utf-8",
        )

        return path

    def test_load_valid_json(self):
        data = {
            "language": "hi",
            "text": "नमस्ते"
        }

        path = self.write_json(
            "valid.json", data
        )

        self.assertEqual(load_json(path), data)

    def test_load_missing_json(self):
        path = self.root / "missing.json"

        with self.assertRaises(DatasetValidationError):
            load_json(path)

    def test_load_malformed_json(self):
        path = self.root / "invalid.json"

        path.write_text(
            '{"invalid":',
            encoding="utf-8",
        )

        with self.assertRaises(DatasetValidationError):
            load_json(path)

    def test_parse_true_values(self):
        for value in [
            True, "true", "TRUE", "1", 1, "yes"
        ]:
            with self.subTest(value=value):
                self.assertIs(
                    parse_boolean(value), True
                )

    def test_parse_false_values(self):
        for value in [
            False, "false", "FALSE", "0", 0, "no"
        ]:
            with self.subTest(value=value):
                self.assertIs(
                    parse_boolean(value), False
                )

    def test_parse_invalid_boolean(self):
        for value in ["maybe", "", None, 2]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_boolean(value)

    def test_parse_numeric_scores(self):
        for value in range(6):
            with self.subTest(value=value):
                self.assertEqual(
                    parse_dimension_score(str(value)),
                    value,
                )

    def test_parse_special_scores(self):
        self.assertEqual(
            parse_dimension_score("n/a"), "N/A"
        )

        self.assertEqual(
            parse_dimension_score("unv"), "UNV"
        )

    def test_parse_invalid_score(self):
        with self.assertRaises(ValueError):
            parse_dimension_score("invalid")

    def test_normalize_csv_record(self):
        record = {
            "record_id": " TEST-001 ",
            "language": " EN ",
            "factual_accuracy": "5",
            "task_critical": "yes",
            "expected_score": "95.5",
            "error_id": "di-001",
            "severity": "major",
            "verification_status": "verified",
            "expected_disposition": "pass",
        }

        result = normalize_csv_record(record)

        self.assertEqual(
            result["record_id"], "TEST-001"
        )

        self.assertEqual(result["language"], "en")
        self.assertEqual(result["factual_accuracy"], 5)
        self.assertIs(result["task_critical"], True)
        self.assertEqual(result["expected_score"], 95.5)
        self.assertEqual(result["error_id"], "DI-001")
        self.assertEqual(result["severity"], "MAJOR")

        self.assertEqual(
            result["verification_status"], "VERIFIED"
        )

        self.assertEqual(
            result["expected_disposition"], "PASS"
        )

        self.assertEqual(
            record["factual_accuracy"], "5"
        )

    def test_normalize_null_expected_score(self):
        for value in [
            "", "NULL", "NONE", "N/A", "UNV"
        ]:
            with self.subTest(value=value):
                result = normalize_csv_record({
                    "expected_score": value
                })

                self.assertIsNone(
                    result["expected_score"]
                )

    def test_load_valid_csv(self):
        path = self.write_csv(
            "valid.csv",
            "record_id,language,factual_accuracy\n"
            "TEST-001,en,5\n"
            "TEST-002,hi,4\n",
        )

        records = load_csv(path)

        self.assertEqual(len(records), 2)

        self.assertEqual(
            records[0]["factual_accuracy"], 5
        )

        self.assertEqual(
            records[1]["language"], "hi"
        )

    def test_load_empty_csv(self):
        path = self.write_csv("empty.csv", "")

        with self.assertRaises(DatasetValidationError):
            load_csv(path)

    def test_csv_header_without_records(self):
        path = self.write_csv(
            "header.csv",
            "record_id,language\n",
        )

        with self.assertRaises(DatasetValidationError):
            load_csv(path)

    def test_csv_duplicate_columns(self):
        path = self.write_csv(
            "duplicate.csv",
            "record_id,record_id\n"
            "TEST-001,TEST-002\n",
        )

        with self.assertRaises(DatasetValidationError):
            load_csv(path)

    def test_csv_malformed_row(self):
        path = self.write_csv(
            "malformed.csv",
            "record_id,language\n"
            "TEST-001,en,extra\n",
        )

        with self.assertRaises(DatasetValidationError):
            load_csv(path)

    def test_csv_missing_column_value(self):
        path = self.write_csv(
            "missing_value.csv",
            "record_id,language\n"
            "TEST-001\n",
        )

        with self.assertRaises(DatasetValidationError):
            load_csv(path)

    def test_csv_invalid_score_value(self):
        path = self.write_csv(
            "invalid_score.csv",
            "record_id,factual_accuracy\n"
            "TEST-001,invalid\n",
        )

        with self.assertRaises(DatasetValidationError):
            load_csv(path)

    def test_make_issue(self):
        issue = self.validator.make_issue(
            "TEST-001",
            "DI-001",
            "Missing required field.",
            "language",
        )

        self.assertEqual(
            issue["record_id"], "TEST-001"
        )

        self.assertEqual(issue["error_id"], "DI-001")
        self.assertEqual(issue["severity"], "MAJOR")
        self.assertEqual(issue["field"], "language")

        self.assertEqual(
            issue["message"],
            "Missing required field.",
        )

    def test_schema_missing_required_field(self):
        schema_validator = Draft202012Validator({
            "type": "object",
            "required": ["record_id"],
        })

        issues = self.validator.schema_issues(
            schema_validator,
            {},
            "TEST-001",
        )

        self.assertEqual(len(issues), 1)
        self.assertEqual(
            issues[0]["error_id"], "DI-001"
        )

    def test_schema_invalid_data_type(self):
        schema_validator = Draft202012Validator({
            "type": "object",
            "properties": {
                "score": {"type": "integer"}
            }
        })

        issues = self.validator.schema_issues(
            schema_validator,
            {"score": "invalid"},
            "TEST-001",
        )

        self.assertEqual(len(issues), 1)
        self.assertEqual(
            issues[0]["error_id"], "DI-002"
        )

        self.assertEqual(
            issues[0]["field"], "score"
        )

    def test_schema_invalid_record_id_pattern(self):
        schema_validator = Draft202012Validator({
            "type": "object",
            "properties": {
                "record_id": {
                    "type": "string",
                    "pattern": "^TEST-[0-9]+$",
                }
            }
        })

        issues = self.validator.schema_issues(
            schema_validator,
            {"record_id": "INVALID"},
            "INVALID",
        )

        self.assertEqual(
            issues[0]["error_id"], "DI-006"
        )

    def test_schema_invalid_enum(self):
        schema_validator = Draft202012Validator({
            "type": "object",
            "properties": {
                "language": {
                    "enum": ["en", "hi"]
                }
            }
        })

        issues = self.validator.schema_issues(
            schema_validator,
            {"language": "invalid"},
            "TEST-001",
        )

        self.assertEqual(
            issues[0]["error_id"], "DI-004"
        )

    def test_unique_record_ids(self):
        records = [
            {"record_id": "TEST-001"},
            {"record_id": "TEST-002"},
        ]

        self.assertEqual(
            self.validator.check_duplicate_ids(records),
            [],
        )

    def test_duplicate_record_ids(self):
        records = [
            {"record_id": "TEST-001"},
            {"record_id": "TEST-001"},
        ]

        issues = self.validator.check_duplicate_ids(
            records
        )

        self.assertEqual(len(issues), 1)

        self.assertEqual(
            issues[0]["error_id"], "DI-003"
        )

        self.assertEqual(
            issues[0]["record_id"], "TEST-001"
        )

    def test_known_taxonomy_error_id(self):
        issues = self.validator.check_error_id(
            "TEST-001", "DI-001"
        )

        self.assertEqual(issues, [])

    def test_unknown_taxonomy_error_id(self):
        issues = self.validator.check_error_id(
            "TEST-001", "UNKNOWN-999"
        )

        self.assertEqual(len(issues), 1)

        self.assertEqual(
            issues[0]["error_id"], "DI-004"
        )

    def test_optional_taxonomy_error_id(self):
        for value in [None, ""]:
            with self.subTest(value=value):
                self.assertEqual(
                    self.validator.check_error_id(
                        "TEST-001", value
                    ),
                    [],
                )

    def test_build_valid_result(self):
        result = self.validator.build_result(
            "sample.csv", 10, []
        )

        self.assertTrue(result["valid"])
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["total_records"], 10)
        self.assertEqual(result["total_issues"], 0)

    def test_build_invalid_result(self):
        issues = [
            self.validator.make_issue(
                "TEST-001",
                "DI-001",
                "Missing field.",
            )
        ]

        result = self.validator.build_result(
            "sample.csv", 10, issues
        )

        self.assertFalse(result["valid"])

        self.assertEqual(
            result["status"], "INVALID"
        )

        self.assertEqual(result["total_issues"], 1)

    def test_validate_llm_dataset(self):
        path = self.write_csv(
            "llm.csv",
            "record_id,language\n"
            "TEST-001,en\n"
            "TEST-002,hi\n",
        )

        result = self.validator.validate_llm_dataset(
            path
        )

        self.assertTrue(result["valid"])
        self.assertEqual(result["total_records"], 2)

    def test_validate_llm_duplicate_records(self):
        path = self.write_csv(
            "llm_duplicate.csv",
            "record_id,language\n"
            "TEST-001,en\n"
            "TEST-001,hi\n",
        )

        result = self.validator.validate_llm_dataset(
            path
        )

        self.assertFalse(result["valid"])

        self.assertIn(
            "DI-003",
            [
                issue["error_id"]
                for issue in result["issues"]
            ],
        )

    def test_validate_annotation_dataset(self):
        data = {
            "metadata": {
                "total_records": 1,
                "languages": ["en"],
            },
            "records": [
                {
                    "record_id": "TEST-001",
                    "language": "en",
                    "expected_errors": [],
                }
            ],
        }

        path = self.write_json(
            "annotation.json", data
        )

        result = (
            self.validator.validate_annotation_dataset(
                path
            )
        )

        self.assertTrue(result["valid"])
        self.assertEqual(result["total_records"], 1)

    def test_annotation_metadata_count_mismatch(self):
        data = {
            "metadata": {
                "total_records": 5,
                "languages": ["en"],
            },
            "records": [
                {
                    "record_id": "TEST-001",
                    "language": "en",
                }
            ],
        }

        path = self.write_json(
            "count_mismatch.json", data
        )

        result = (
            self.validator.validate_annotation_dataset(
                path
            )
        )

        self.assertFalse(result["valid"])

        self.assertIn(
            "metadata.total_records",
            [
                issue["field"]
                for issue in result["issues"]
            ],
        )

    def test_annotation_undeclared_language(self):
        data = {
            "metadata": {
                "total_records": 1,
                "languages": ["en"],
            },
            "records": [
                {
                    "record_id": "TEST-001",
                    "language": "hi",
                }
            ],
        }

        path = self.write_json(
            "language_mismatch.json", data
        )

        result = (
            self.validator.validate_annotation_dataset(
                path
            )
        )

        self.assertFalse(result["valid"])

        self.assertIn(
            "DI-004",
            [
                issue["error_id"]
                for issue in result["issues"]
            ],
        )

    def test_validate_all_success(self):
        llm_result = self.validator.build_result(
            "llm.csv", 10, []
        )

        annotation_result = self.validator.build_result(
            "annotation.json", 5, []
        )

        with patch.object(
            self.validator,
            "validate_llm_dataset",
            return_value=llm_result,
        ), patch.object(
            self.validator,
            "validate_annotation_dataset",
            return_value=annotation_result,
        ):
            result = self.validator.validate_all()

        self.assertTrue(result["valid"])
        self.assertEqual(result["total_datasets"], 2)
        self.assertEqual(result["total_records"], 15)
        self.assertEqual(result["total_issues"], 0)

    def test_validate_all_loading_failure(self):
        annotation_result = self.validator.build_result(
            "annotation.json", 5, []
        )

        with patch.object(
            self.validator,
            "validate_llm_dataset",
            side_effect=DatasetValidationError(
                "Unable to load dataset."
            ),
        ), patch.object(
            self.validator,
            "validate_annotation_dataset",
            return_value=annotation_result,
        ):
            result = self.validator.validate_all()

        self.assertFalse(result["valid"])
        self.assertEqual(result["total_datasets"], 2)
        self.assertEqual(result["total_issues"], 1)

        self.assertEqual(
            result["datasets"][0]["issues"][0]["error_id"],
            "DI-005",
        )


if __name__ == "__main__":
    unittest.main()
