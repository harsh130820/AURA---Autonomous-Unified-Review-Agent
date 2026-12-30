
"""
AURA Integrated Quality Checker Tests.

Tests LLM evaluation, multi-task annotation assessment,
automated findings, human review requirements, preliminary
dispositions, dataset evaluation, and aggregate reporting.

Run:
    python -m unittest tests.test_quality_checker -v
"""

import unittest

from pathlib import Path
from unittest.mock import patch

from src.quality_checker import QualityChecker


class TestQualityChecker(unittest.TestCase):
    """Automated tests for the AURA quality checker."""

    def setUp(self):
        patcher = patch(
            "src.quality_checker.DatasetValidator"
        )
        self.mock_validator = patcher.start()
        self.addCleanup(patcher.stop)

        self.checker = QualityChecker()

    def make_record(
        self,
        task_type,
        reference,
        annotation,
        **extra,
    ):
        """Create a synthetic annotation record."""

        return {
            "record_id": "TEST-001",
            "task_type": task_type,
            "language": "en",
            "reference": reference,
            "annotation": annotation,
            **extra,
        }

    def finding_categories(self, result):
        return [
            finding["category"]
            for finding in result["findings"]
        ]

    # -----------------------------------------
    # Finding and result generation
    # -----------------------------------------

    def test_create_finding(self):
        finding = self.checker.create_finding(
            "TEST_ERROR",
            "MAJOR",
            "Synthetic error.",
        )

        self.assertEqual(
            finding["category"], "TEST_ERROR"
        )
        self.assertEqual(finding["severity"], "MAJOR")
        self.assertEqual(
            finding["message"], "Synthetic error."
        )
        self.assertEqual(
            finding["source"], "automated_check"
        )

    def test_create_result(self):
        record = {
            "record_id": "TEST-001",
            "task_type": "ocr",
            "language": "hi",
        }

        result = self.checker.create_result(record)

        self.assertEqual(
            result["record_id"], "TEST-001"
        )
        self.assertEqual(result["task_type"], "ocr")
        self.assertEqual(result["language"], "hi")
        self.assertEqual(result["metrics"], {})
        self.assertEqual(result["findings"], [])
        self.assertFalse(result["review_required"])

    def test_create_result_defaults(self):
        result = self.checker.create_result({})

        self.assertEqual(
            result["record_id"], "UNKNOWN"
        )
        self.assertEqual(
            result["task_type"], "unknown"
        )
        self.assertEqual(result["language"], "und")
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    def test_result_independence(self):
        first = self.checker.create_result({})
        second = self.checker.create_result({})

        first["metrics"]["test"] = 1
        first["findings"].append({"severity": "MINOR"})

        self.assertEqual(second["metrics"], {})
        self.assertEqual(second["findings"], [])

    def test_require_review(self):
        result = self.checker.create_result({})

        self.checker.require_review(
            result, "Human verification required."
        )

        self.assertTrue(result["review_required"])
        self.assertIn(
            "Human verification required.",
            result["review_reasons"],
        )

    # -----------------------------------------
    # Preliminary dispositions
    # -----------------------------------------

    def test_finalize_pass(self):
        result = self.checker.create_result({})
        result = self.checker.finalize_result(result)

        self.assertEqual(result["disposition"], "PASS")

    def test_finalize_major_failure(self):
        result = self.checker.create_result({})

        result["findings"].append(
            self.checker.create_finding(
                "TEST_ERROR", "MAJOR", "Major error."
            )
        )

        result = self.checker.finalize_result(result)

        self.assertEqual(result["disposition"], "FAIL")

    def test_finalize_critical_failure(self):
        result = self.checker.create_result({})

        result["findings"].append(
            self.checker.create_finding(
                "SAFETY_ERROR",
                "CRITICAL",
                "Critical error.",
            )
        )

        result = self.checker.finalize_result(result)

        self.assertEqual(result["disposition"], "FAIL")

    def test_finalize_minor_finding(self):
        result = self.checker.create_result({})

        result["findings"].append(
            self.checker.create_finding(
                "FORMATTING",
                "MINOR",
                "Formatting issue.",
            )
        )

        result = self.checker.finalize_result(result)

        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    def test_finalize_review_required(self):
        result = self.checker.create_result({})

        self.checker.require_review(
            result, "Contextual review required."
        )

        result = self.checker.finalize_result(result)

        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    def test_failure_overrides_review(self):
        result = self.checker.create_result({})

        self.checker.require_review(
            result, "Human review required."
        )

        result["findings"].append(
            self.checker.create_finding(
                "TEST_ERROR", "MAJOR", "Major error."
            )
        )

        result = self.checker.finalize_result(result)

        self.assertEqual(result["disposition"], "FAIL")
        self.assertTrue(result["review_required"])

    # -----------------------------------------
    # LLM response evaluation
    # -----------------------------------------

    def test_llm_nonempty_response(self):
        record = {
            "record_id": "LLM-001",
            "task_type": "llm_evaluation",
            "language": "en",
            "prompt": "What is Python?",
            "response": "Python is a programming language.",
        }

        result = self.checker.evaluate_llm_record(record)

        self.assertFalse(
            result["metrics"]["response_empty"]
        )
        self.assertEqual(
            result["metrics"]["response_words"], 5
        )
        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    def test_llm_empty_response(self):
        record = {
            "record_id": "LLM-002",
            "prompt": "Explain gravity.",
            "response": "",
        }

        result = self.checker.evaluate_llm_record(record)

        self.assertTrue(
            result["metrics"]["response_empty"]
        )
        self.assertIn(
            "EMPTY_RESPONSE",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    def test_llm_whitespace_response(self):
        result = self.checker.evaluate_llm_record({
            "prompt": "Explain gravity.",
            "response": "   \n  ",
        })

        self.assertTrue(
            result["metrics"]["response_empty"]
        )
        self.assertEqual(result["disposition"], "FAIL")

    @patch("src.quality_checker.text_quality_metrics")
    def test_llm_reference_comparison(self, mock_metrics):
        mock_metrics.return_value = {
            "exact_match": True,
            "cer": 0.0,
            "wer": 0.0,
        }

        result = self.checker.evaluate_llm_record({
            "prompt": "What is 2 + 2?",
            "response": "4",
            "reference": "4",
        })

        mock_metrics.assert_called_once_with("4", "4")

        self.assertEqual(
            result["metrics"]["reference_comparison"],
            mock_metrics.return_value,
        )
        self.assertTrue(result["review_required"])

    def test_llm_hindi_response(self):
        response = "पृथ्वी सूर्य की परिक्रमा करती है।"

        result = self.checker.evaluate_llm_record({
            "language": "hi",
            "prompt": "पृथ्वी किसकी परिक्रमा करती है?",
            "response": response,
        })

        self.assertEqual(result["language"], "hi")
        self.assertEqual(
            result["metrics"]["response_characters"],
            len(response),
        )
        self.assertTrue(result["review_required"])

    def test_llm_without_reference(self):
        result = self.checker.evaluate_llm_record({
            "prompt": "Explain AI.",
            "response": "Artificial intelligence.",
            "reference": "",
        })

        self.assertNotIn(
            "reference_comparison",
            result["metrics"],
        )

    # -----------------------------------------
    # Text classification
    # -----------------------------------------

    def test_classification_correct_label(self):
        record = self.make_record(
            "text_classification",
            "positive",
            "positive",
            allowed_labels=["positive", "negative"],
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["metrics"]["label_match"])
        self.assertEqual(result["disposition"], "PASS")

    def test_classification_incorrect_label(self):
        record = self.make_record(
            "text_classification",
            "positive",
            "negative",
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertIn(
            "LABEL_MISMATCH",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    def test_classification_unsupported_label(self):
        record = self.make_record(
            "text_classification",
            "positive",
            "unknown",
            allowed_labels=["positive", "negative"],
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertIn(
            "INVALID_LABEL",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    # -----------------------------------------
    # Named entity recognition
    # -----------------------------------------

    @patch("src.quality_checker.ner_metrics")
    def test_ner_correct_entities(self, mock_metrics):
        mock_metrics.return_value = {
            "false_positives": 0,
            "false_negatives": 0,
        }

        record = self.make_record(
            "named_entity_recognition", [], []
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    @patch("src.quality_checker.ner_metrics")
    def test_ner_entity_mismatch(self, mock_metrics):
        mock_metrics.return_value = {
            "false_positives": 1,
            "false_negatives": 1,
        }

        record = self.make_record(
            "named_entity_recognition", [], []
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertIn(
            "ENTITY_MISMATCH",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    # -----------------------------------------
    # OCR and text evaluation
    # -----------------------------------------

    @patch("src.quality_checker.text_quality_metrics")
    def test_text_annotation_config(self, mock_metrics):
        config = {
            "text_normalization": "NFC",
            "case_sensitive": False,
        }

        self.checker.evaluate_text_annotation(
            "HELLO", "hello", config
        )

        mock_metrics.assert_called_once_with(
            "HELLO",
            "hello",
            normalization="NFC",
            case_sensitive=False,
        )

    def test_ocr_exact_match(self):
        record = self.make_record(
            "ocr", "Hello world", "Hello world"
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["metrics"]["exact_match"])
        self.assertAlmostEqual(result["metrics"]["cer"], 0)
        self.assertEqual(result["disposition"], "PASS")

    def test_ocr_text_mismatch(self):
        record = self.make_record(
            "ocr", "Hello world", "Hello word"
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertIn(
            "OCR_TEXT_MISMATCH",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    def test_ocr_tolerance_review(self):
        record = self.make_record(
            "ocr", "Hello world", "Hello word"
        )

        result = self.checker.evaluate_annotation_record(
            record,
            {"ocr_exact_match_required": False},
        )

        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    def test_ocr_hindi_exact_match(self):
        record = self.make_record(
            "ocr",
            "भारतीय दर्शन",
            "भारतीय दर्शन",
            language="hi",
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["metrics"]["exact_match"])
        self.assertAlmostEqual(result["metrics"]["cer"], 0)
        self.assertEqual(result["disposition"], "PASS")

    @patch("src.quality_checker.text_quality_metrics")
    def test_ocr_undefined_cer(self, mock_metrics):
        mock_metrics.return_value = {
            "cer": None,
            "wer": None,
            "exact_match": True,
        }

        record = self.make_record("ocr", "", "")

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    # -----------------------------------------
    # Audio transcription
    # -----------------------------------------

    def test_transcription_exact_match(self):
        record = self.make_record(
            "audio_transcription",
            "This is a test",
            "This is a test",
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["metrics"]["exact_match"])
        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    def test_transcription_mismatch(self):
        record = self.make_record(
            "audio_transcription",
            "This is a test",
            "This was a test",
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertFalse(result["metrics"]["exact_match"])
        self.assertTrue(result["review_required"])
        self.assertIn(
            "Transcription differs from reference.",
            result["review_reasons"],
        )

    @patch("src.quality_checker.text_quality_metrics")
    def test_transcription_undefined_metrics(
        self, mock_metrics
    ):
        mock_metrics.return_value = {
            "cer": None,
            "wer": None,
            "exact_match": True,
        }

        record = self.make_record(
            "audio_transcription", "", ""
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertIn(
            "A transcription error rate is undefined.",
            result["review_reasons"],
        )

    # -----------------------------------------
    # Bounding box evaluation
    # -----------------------------------------

    def test_bounding_box_exact_match(self):
        record = self.make_record(
            "image_bounding_box",
            [0, 0, 10, 10],
            [0, 0, 10, 10],
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertAlmostEqual(result["metrics"]["iou"], 1)
        self.assertEqual(result["disposition"], "PASS")

    def test_bounding_box_low_iou(self):
        record = self.make_record(
            "image_bounding_box",
            [0, 0, 10, 10],
            [20, 20, 30, 30],
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertIn(
            "LOW_BOUNDING_BOX_IOU",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    @patch("src.quality_checker.bounding_box_iou")
    def test_bounding_box_threshold(self, mock_iou):
        mock_iou.return_value = 0.6

        record = self.make_record(
            "image_bounding_box", [], []
        )

        result = self.checker.evaluate_annotation_record(
            record, {"iou_threshold": 0.8}
        )

        self.assertEqual(result["disposition"], "FAIL")

    @patch("src.quality_checker.bounding_box_iou")
    def test_bounding_box_threshold_boundary(
        self, mock_iou
    ):
        mock_iou.return_value = 0.5

        record = self.make_record(
            "image_bounding_box", [], []
        )

        result = self.checker.evaluate_annotation_record(
            record, {"iou_threshold": 0.5}
        )

        self.assertEqual(result["disposition"], "PASS")

    # -----------------------------------------
    # Image segmentation
    # -----------------------------------------

    @patch("src.quality_checker.mask_iou")
    def test_segmentation_high_iou(self, mock_iou):
        mock_iou.return_value = 0.95

        record = self.make_record(
            "image_segmentation", [], []
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertEqual(result["disposition"], "PASS")

    @patch("src.quality_checker.mask_iou")
    def test_segmentation_low_iou(self, mock_iou):
        mock_iou.return_value = 0.2

        record = self.make_record(
            "image_segmentation", [], []
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertIn(
            "LOW_MASK_IOU",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    @patch("src.quality_checker.mask_iou")
    def test_segmentation_undefined_iou(self, mock_iou):
        mock_iou.return_value = None

        record = self.make_record(
            "image_segmentation", [], []
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    # -----------------------------------------
    # RLHF preference evaluation
    # -----------------------------------------

    @patch("src.quality_checker.preference_match")
    def test_rlhf_matching_preference(self, mock_match):
        mock_match.return_value = True

        record = self.make_record(
            "rlhf_preference", "A", "A"
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(
            result["metrics"]["preference_match"]
        )
        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    @patch("src.quality_checker.preference_match")
    def test_rlhf_preference_mismatch(self, mock_match):
        mock_match.return_value = False

        record = self.make_record(
            "rlhf_preference", "A", "B"
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertFalse(
            result["metrics"]["preference_match"]
        )
        self.assertEqual(len(result["review_reasons"]), 2)

    # -----------------------------------------
    # Annotator agreement
    # -----------------------------------------

    @patch("src.quality_checker.cohens_kappa")
    @patch("src.quality_checker.percentage_agreement")
    def test_high_annotator_agreement(
        self, mock_agreement, mock_kappa
    ):
        mock_agreement.return_value = 1.0
        mock_kappa.return_value = 1.0

        record = self.make_record(
            "annotator_agreement",
            ["A", "B"],
            ["A", "B"],
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertEqual(result["disposition"], "PASS")

    @patch("src.quality_checker.cohens_kappa")
    @patch("src.quality_checker.percentage_agreement")
    def test_low_annotator_agreement(
        self, mock_agreement, mock_kappa
    ):
        mock_agreement.return_value = 0.5
        mock_kappa.return_value = 0.0

        record = self.make_record(
            "annotator_agreement",
            ["A", "B"],
            ["A", "A"],
        )

        result = self.checker.evaluate_annotation_record(
            record, {"agreement_threshold": 0.8}
        )

        self.assertIn(
            "LOW_ANNOTATOR_AGREEMENT",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    @patch("src.quality_checker.cohens_kappa")
    @patch("src.quality_checker.percentage_agreement")
    def test_undefined_kappa(
        self, mock_agreement, mock_kappa
    ):
        mock_agreement.return_value = 1.0
        mock_kappa.return_value = None

        record = self.make_record(
            "annotator_agreement", ["A"], ["A"]
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    # -----------------------------------------
    # Data validation
    # -----------------------------------------

    def test_required_fields_present(self):
        record = self.make_record(
            "data_validation",
            {"required_fields": ["name", "language"]},
            {"name": "Sample", "language": "en"},
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertEqual(
            result["metrics"]["missing_fields"], 0
        )
        self.assertTrue(
            result["metrics"]["required_fields_present"]
        )
        self.assertTrue(result["review_required"])

    def test_missing_required_fields(self):
        record = self.make_record(
            "data_validation",
            {"required_fields": ["name", "language"]},
            {"name": "Sample"},
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertEqual(
            result["metrics"]["missing_fields"], 1
        )
        self.assertIn(
            "MISSING_REQUIRED_FIELDS",
            self.finding_categories(result),
        )
        self.assertEqual(result["disposition"], "FAIL")

    def test_invalid_data_validation_structure(self):
        record = self.make_record(
            "data_validation", "invalid", []
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    # -----------------------------------------
    # Unsupported tasks and error handling
    # -----------------------------------------

    def test_unsupported_task(self):
        record = self.make_record(
            "unknown_task", None, None
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )

    @patch("src.quality_checker.bounding_box_iou")
    def test_metric_calculation_error(self, mock_iou):
        mock_iou.side_effect = ValueError(
            "Invalid bounding box."
        )

        record = self.make_record(
            "image_bounding_box", [], []
        )

        result = self.checker.evaluate_annotation_record(
            record
        )

        self.assertTrue(result["review_required"])
        self.assertEqual(
            result["disposition"], "REVIEW_REQUIRED"
        )
        self.assertTrue(
            any(
                "Metric calculation could not complete"
                in reason
                for reason in result["review_reasons"]
            )
        )

    # -----------------------------------------
    # Aggregate quality statistics
    # -----------------------------------------

    def test_empty_summary(self):
        summary = self.checker.summarize_results([])

        self.assertEqual(summary["total_records"], 0)
        self.assertEqual(summary["passed"], 0)
        self.assertEqual(summary["failed"], 0)
        self.assertIsNone(summary["pass_rate"])

    def test_mixed_result_summary(self):
        passed = self.checker.create_result({
            "task_type": "ocr"
        })

        failed = self.checker.create_result({
            "task_type": "text_classification"
        })

        pending = self.checker.create_result({
            "task_type": "llm_evaluation"
        })

        failed["findings"].append(
            self.checker.create_finding(
                "LABEL_MISMATCH",
                "MAJOR",
                "Incorrect label.",
            )
        )

        self.checker.require_review(
            pending, "Contextual review."
        )

        results = [
            self.checker.finalize_result(passed),
            self.checker.finalize_result(failed),
            self.checker.finalize_result(pending),
        ]

        summary = self.checker.summarize_results(results)

        self.assertEqual(summary["total_records"], 3)
        self.assertEqual(summary["passed"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(
            summary["pending_disposition"], 1
        )
        self.assertEqual(summary["review_required"], 1)
        self.assertAlmostEqual(summary["pass_rate"], 33.33)

        self.assertEqual(
            summary["severity_distribution"]["MAJOR"], 1
        )
        self.assertEqual(
            summary["finding_distribution"][
                "LABEL_MISMATCH"
            ],
            1,
        )
        self.assertEqual(
            summary["task_distribution"]["ocr"], 1
        )

    # -----------------------------------------
    # Dataset evaluation
    # -----------------------------------------

    @patch("src.quality_checker.load_csv")
    def test_invalid_llm_dataset(self, mock_loader):
        self.checker.validator.validate_llm_dataset.return_value = {
            "valid": False
        }

        result = self.checker.evaluate_llm_dataset(
            Path("invalid.csv")
        )

        self.assertEqual(
            result["status"], "INVALID_DATASET"
        )
        self.assertEqual(result["results"], [])
        self.assertIsNone(result["summary"])
        mock_loader.assert_not_called()

    @patch("src.quality_checker.load_csv")
    def test_valid_llm_dataset(self, mock_loader):
        self.checker.validator.validate_llm_dataset.return_value = {
            "valid": True
        }

        mock_loader.return_value = [
            {
                "record_id": "LLM-001",
                "task_type": "llm_evaluation",
                "prompt": "Explain AI.",
                "response": "Artificial intelligence.",
            }
        ]

        result = self.checker.evaluate_llm_dataset(
            Path("sample.csv")
        )

        self.assertEqual(result["status"], "EVALUATED")
        self.assertEqual(
            result["summary"]["total_records"], 1
        )
        self.assertEqual(
            result["summary"]["review_required"], 1
        )

    @patch("src.quality_checker.load_json")
    def test_invalid_annotation_dataset(self, mock_loader):
        self.checker.validator.validate_annotation_dataset.return_value = {
            "valid": False
        }

        result = self.checker.evaluate_annotation_dataset(
            Path("invalid.json")
        )

        self.assertEqual(
            result["status"], "INVALID_DATASET"
        )
        self.assertEqual(result["results"], [])
        self.assertIsNone(result["summary"])
        mock_loader.assert_not_called()

    @patch("src.quality_checker.load_json")
    def test_valid_annotation_dataset(self, mock_loader):
        self.checker.validator.validate_annotation_dataset.return_value = {
            "valid": True
        }

        mock_loader.return_value = {
            "metadata": {
                "evaluation_config": {}
            },
            "records": [
                self.make_record(
                    "text_classification",
                    "positive",
                    "positive",
                )
            ],
        }

        result = self.checker.evaluate_annotation_dataset(
            Path("annotation.json")
        )

        self.assertEqual(result["status"], "EVALUATED")
        self.assertEqual(result["summary"]["passed"], 1)

    @patch("src.quality_checker.load_json")
    def test_annotation_dataset_config(self, mock_loader):
        self.checker.validator.validate_annotation_dataset.return_value = {
            "valid": True
        }

        mock_loader.return_value = {
            "metadata": {
                "evaluation_config": {
                    "ocr_exact_match_required": False
                }
            },
            "records": [
                self.make_record(
                    "ocr", "hello", "helo"
                )
            ],
        }

        result = self.checker.evaluate_annotation_dataset(
            Path("annotation.json")
        )

        self.assertEqual(
            result["results"][0]["disposition"],
            "REVIEW_REQUIRED",
        )

    # -----------------------------------------
    # Integrated evaluation
    # -----------------------------------------

    def test_evaluate_all_success(self):
        record = self.checker.create_result({
            "task_type": "ocr"
        })

        record = self.checker.finalize_result(record)

        with patch.object(
            self.checker,
            "evaluate_llm_dataset",
            return_value={
                "validation": {"valid": True},
                "results": [],
            },
        ), patch.object(
            self.checker,
            "evaluate_annotation_dataset",
            return_value={
                "validation": {"valid": True},
                "results": [record],
            },
        ):
            result = self.checker.evaluate_all()

        self.assertEqual(result["project"], "AURA")
        self.assertEqual(result["status"], "EVALUATED")
        self.assertEqual(result["total_datasets"], 2)
        self.assertEqual(result["summary"]["passed"], 1)

    def test_evaluate_all_validation_failure(self):
        with patch.object(
            self.checker,
            "evaluate_llm_dataset",
            return_value={
                "validation": {"valid": False},
                "results": [],
            },
        ), patch.object(
            self.checker,
            "evaluate_annotation_dataset",
            return_value={
                "validation": {"valid": True},
                "results": [],
            },
        ):
            result = self.checker.evaluate_all()

        self.assertEqual(
            result["status"], "VALIDATION_FAILED"
        )
        self.assertEqual(result["total_datasets"], 2)


if __name__ == "__main__":
    unittest.main()
