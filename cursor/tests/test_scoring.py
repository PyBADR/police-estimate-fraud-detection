"""
Unit tests for SmartOps Claims Fraud Detection scoring logic.
Tests all critical paths and edge cases for the scoring rules.
"""

import sys
import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.logic.scoring import (
    suspicion_rules, get_risk_level, should_flag_for_review, 
    format_scoring_result
)
from src.utils.diff import parts_diff, fuzzy_parts_match, amount_comparison
from src.connectors.mongo import validate_connection


class TestScoringRules(unittest.TestCase):
    """Test cases for the main scoring logic."""
    
    def setUp(self):
        """Set up test data for each test case."""
        self.base_police = {
            'incident_ts': datetime(2025, 11, 19, 20, 5, 0),
            'impact_side': 'rear',
            'severity': 'moderate',
            'parts_expected': ['rear_bumper', 'tail_light_right'],
            'doc_quality_score': 0.82
        }
        
        self.base_estimate = {
            'estimate_ts': datetime(2025, 11, 20, 8, 15, 0),
            'garage_id': 'G-ALFA-019',
            'items': [
                {'part': 'rear_bumper', 'operation': 'replace', 'qty': 1, 'unit_price': 600.0, 'subtotal': 600.0},
                {'part': 'tail_light_right', 'operation': 'replace', 'qty': 1, 'unit_price': 220.0, 'subtotal': 220.0}
            ],
            'total_estimate': 820.0,
            'images_present': True
        }
        
        self.base_claim = {
            'claim_id': 'C-20001',
            'policy_id': 'P-7001',
            'claimed_amount': 820.0
        }
        
        self.base_policy = {
            'policy_id': 'P-7001',
            'premium': 220.0,
            'vehicle_age_years': 6.0,
            'past_claims_12m': 1
        }
        
        self.base_events = []
    
    def test_no_issues_low_score(self):
        """Test case where everything matches - should have low suspicion score."""
        score, reasons = suspicion_rules(
            self.base_police, self.base_estimate, 
            self.base_claim, self.base_policy, self.base_events
        )
        
        self.assertLess(score, 0.3, "Score should be low when no issues detected")
        self.assertEqual(len(reasons), 0, "Should have no reasons when no issues")
    
    def test_parts_mismatch_rule(self):
        """Test parts mismatch detection (0.35 points)."""
        # Create estimate with unexpected parts
        estimate_with_mismatch = self.base_estimate.copy()
        estimate_with_mismatch['items'] = [
            {'part': 'front_bumper', 'operation': 'replace', 'qty': 1, 'unit_price': 600.0, 'subtotal': 600.0},
            {'part': 'tail_light_left', 'operation': 'replace', 'qty': 1, 'unit_price': 220.0, 'subtotal': 220.0}
        ]
        
        score, reasons = suspicion_rules(
            self.base_police, estimate_with_mismatch,
            self.base_claim, self.base_policy, self.base_events
        )
        
        self.assertGreaterEqual(score, 0.35, "Should add 0.35 for parts mismatch")
        self.assertTrue(any('mismatch' in reason.lower() for reason in reasons))
    
    def test_amount_spike_rule(self):
        """Test amount spike detection (0.25 points)."""
        # Create estimate with very high amount
        high_estimate = self.base_estimate.copy()
        high_estimate['total_estimate'] = 5000.0  # Much higher than baseline
        
        score, reasons = suspicion_rules(
            self.base_police, high_estimate,
            self.base_claim, self.base_policy, self.base_events
        )
        
        self.assertGreaterEqual(score, 0.25, "Should add 0.25 for amount spike")
        self.assertTrue(any('higher than expected' in reason.lower() for reason in reasons))
    
    def test_sequence_anomaly_rule(self):
        """Test sequence anomaly detection (0.15 points)."""
        # Create estimate timestamp before incident
        early_estimate = self.base_estimate.copy()
        early_estimate['estimate_ts'] = datetime(2025, 11, 19, 19, 0, 0)  # Before incident
        
        score, reasons = suspicion_rules(
            self.base_police, early_estimate,
            self.base_claim, self.base_policy, self.base_events
        )
        
        self.assertGreaterEqual(score, 0.15, "Should add 0.15 for sequence anomaly")
        self.assertTrue(any('before incident' in reason.lower() for reason in reasons))
    
    def test_history_pressure_rule(self):
        """Test history pressure detection (0.15 points)."""
        # Create policy with high claims frequency
        high_claims_policy = self.base_policy.copy()
        high_claims_policy['past_claims_12m'] = 4
        
        score, reasons = suspicion_rules(
            self.base_police, self.base_estimate,
            self.base_claim, high_claims_policy, self.base_events
        )
        
        self.assertGreaterEqual(score, 0.15, "Should add 0.15 for high claims frequency")
        self.assertTrue(any('claims frequency' in reason.lower() for reason in reasons))
    
    def test_document_quality_rule(self):
        """Test document quality detection (0.10 points)."""
        # Create police report with low quality score
        low_quality_police = self.base_police.copy()
        low_quality_police['doc_quality_score'] = 0.5
        
        score, reasons = suspicion_rules(
            low_quality_police, self.base_estimate,
            self.base_claim, self.base_policy, self.base_events
        )
        
        self.assertGreaterEqual(score, 0.10, "Should add 0.10 for low document quality")
        self.assertTrue(any('quality' in reason.lower() for reason in reasons))
    
    def test_multiple_issues_cumulative_score(self):
        """Test that multiple issues result in cumulative scoring."""
        # Create scenario with multiple issues
        problematic_estimate = {
            'estimate_ts': datetime(2025, 11, 19, 19, 0, 0),  # Before incident
            'items': [
                {'part': 'front_bumper', 'operation': 'replace', 'qty': 1, 'unit_price': 600.0, 'subtotal': 600.0}
            ],
            'total_estimate': 5000.0,  # Very high
            'images_present': False
        }
        
        problematic_policy = {
            'premium': 200.0,
            'vehicle_age_years': 5.0,
            'past_claims_12m': 4  # High frequency
        }
        
        low_quality_police = {
            'incident_ts': datetime(2025, 11, 19, 20, 5, 0),
            'parts_expected': ['rear_bumper'],
            'doc_quality_score': 0.4  # Low quality
        }
        
        score, reasons = suspicion_rules(
            low_quality_police, problematic_estimate,
            self.base_claim, problematic_policy, self.base_events
        )
        
        # Should have multiple issues (parts mismatch + amount spike + sequence + history + quality)
        expected_min_score = 0.35 + 0.25 + 0.15 + 0.15 + 0.10
        self.assertGreaterEqual(score, expected_min_score * 0.8, "Should accumulate multiple penalties")
        self.assertGreaterEqual(len(reasons), 3, "Should have multiple reasons")
    
    def test_score_capped_at_one(self):
        """Test that score is capped at 1.0 even with extreme issues."""
        # Create extreme scenario that would exceed 1.0
        extreme_estimate = {
            'estimate_ts': datetime(2025, 11, 19, 19, 0, 0),
            'items': [
                {'part': 'engine', 'operation': 'replace', 'qty': 1, 'unit_price': 10000.0, 'subtotal': 10000.0}
            ],
            'total_estimate': 50000.0,
            'images_present': False
        }
        
        extreme_policy = {
            'premium': 100.0,
            'vehicle_age_years': 1.0,
            'past_claims_12m': 10
        }
        
        extreme_police = {
            'incident_ts': datetime(2025, 11, 19, 20, 5, 0),
            'parts_expected': ['rear_bumper'],
            'doc_quality_score': 0.1
        }
        
        score, reasons = suspicion_rules(
            extreme_police, extreme_estimate,
            self.base_claim, extreme_policy, self.base_events
        )
        
        self.assertLessEqual(score, 1.0, "Score should be capped at 1.0")
        self.assertEqual(score, 1.0, "Score should be exactly 1.0 for extreme case")


class TestUtilityFunctions(unittest.TestCase):
    """Test cases for utility functions."""
    
    def test_get_risk_level(self):
        """Test risk level categorization."""
        self.assertEqual(get_risk_level(0.1), "LOW")
        self.assertEqual(get_risk_level(0.4), "MEDIUM")
        self.assertEqual(get_risk_level(0.6), "HIGH")
        self.assertEqual(get_risk_level(0.8), "CRITICAL")
    
    def test_should_flag_for_review(self):
        """Test review flagging logic."""
        self.assertFalse(should_flag_for_review(0.6, 0.7))
        self.assertTrue(should_flag_for_review(0.8, 0.7))
        self.assertTrue(should_flag_for_review(0.7, 0.7))
    
    def test_format_scoring_result(self):
        """Test result formatting."""
        result = format_scoring_result("C-123", 0.75, ["Test reason"], 0.7)
        
        self.assertEqual(result['claim_id'], "C-123")
        self.assertEqual(result['suspicion_score'], 0.75)
        self.assertEqual(result['risk_level'], "CRITICAL")
        self.assertTrue(result['flag_for_review'])
        self.assertEqual(result['reasons'], ["Test reason"])


class TestPartsDiff(unittest.TestCase):
    """Test cases for parts difference analysis."""
    
    def test_exact_match(self):
        """Test when parts match exactly."""
        expected = ['rear_bumper', 'tail_light']
        actual = [
            {'part': 'rear_bumper', 'operation': 'replace'},
            {'part': 'tail_light', 'operation': 'replace'}
        ]
        
        result = parts_diff(expected, actual)
        
        self.assertEqual(len(result['extra_in_estimate']), 0)
        self.assertEqual(len(result['missing_from_estimate']), 0)
        self.assertEqual(result['similarity_score'], 1.0)
    
    def test_parts_mismatch(self):
        """Test when parts don't match."""
        expected = ['rear_bumper']
        actual = [
            {'part': 'front_bumper', 'operation': 'replace'},
            {'part': 'headlight', 'operation': 'replace'}
        ]
        
        result = parts_diff(expected, actual)
        
        self.assertEqual(result['extra_in_estimate'], ['front_bumper', 'headlight'])
        self.assertEqual(result['missing_from_estimate'], ['rear_bumper'])
        self.assertEqual(result['similarity_score'], 0.0)
    
    def test_fuzzy_matching(self):
        """Test fuzzy matching for similar part names."""
        expected = ['bumper']
        actual = [{'part': 'front_bumper', 'operation': 'replace'}]
        
        result = fuzzy_parts_match(expected, actual, threshold=0.6)
        
        self.assertEqual(len(result['fuzzy_matches']), 1)
        self.assertGreater(result['fuzzy_matches'][0]['similarity'], 0.6)


class TestAmountComparison(unittest.TestCase):
    """Test cases for amount comparison analysis."""
    
    def test_normal_amount(self):
        """Test normal amount within expected range."""
        result = amount_comparison(1000.0, 800.0)
        
        self.assertEqual(result['risk_level'], 'low')
        self.assertFalse(result['is_suspicious'])
        self.assertEqual(result['ratio'], 1.25)
    
    def test_suspicious_amount(self):
        """Test suspicious high amount."""
        result = amount_comparison(3000.0, 800.0)
        
        self.assertEqual(result['risk_level'], 'critical')
        self.assertTrue(result['is_suspicious'])
        self.assertEqual(result['ratio'], 3.75)
    
    def test_invalid_baseline(self):
        """Test handling of invalid baseline."""
        result = amount_comparison(1000.0, 0.0)
        
        self.assertEqual(result['comparison'], 'invalid_baseline')
        self.assertIsNone(result['ratio'])


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and error handling."""
    
    def test_empty_data(self):
        """Test handling of empty or missing data."""
        score, reasons = suspicion_rules({}, {}, {}, {}, [])
        
        # Should not crash and should return some score
        self.assertIsInstance(score, float)
        self.assertIsInstance(reasons, list)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)
    
    def test_none_values(self):
        """Test handling of None values in data."""
        police = {'parts_expected': None, 'doc_quality_score': None}
        estimate = {'items': None, 'total_estimate': None}
        policy = {'premium': None, 'vehicle_age_years': None}
        
        score, reasons = suspicion_rules(police, estimate, {}, policy, [])
        
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)
    
    def test_string_timestamps(self):
        """Test handling of string timestamps."""
        police = {
            'incident_ts': '2025-11-19T20:05:00Z',
            'parts_expected': ['rear_bumper']
        }
        estimate = {
            'estimate_ts': '2025-11-19T19:00:00Z',  # Before incident
            'items': [{'part': 'rear_bumper'}],
            'total_estimate': 1000.0
        }
        
        score, reasons = suspicion_rules(police, estimate, {}, {}, [])
        
        # Should detect sequence anomaly
        self.assertGreater(score, 0.0)
        self.assertTrue(any('before incident' in reason.lower() for reason in reasons))


if __name__ == '__main__':
    # Run all tests
    unittest.main(verbosity=2)
