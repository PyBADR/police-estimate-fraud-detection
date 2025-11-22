"""
Utility functions for comparing and analyzing differences between
police reports and garage estimates in fraud detection.
"""

from typing import Dict, List, Set, Any, Tuple
from difflib import SequenceMatcher


def parts_diff(expected: List[str], actual: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compare expected parts from police report with actual parts in estimate.
    
    Args:
        expected: List of expected parts from police report
        actual: List of estimate items with part information
        
    Returns:
        Dict containing:
        - extra_in_estimate: Parts in estimate not expected from police report
        - missing_from_estimate: Expected parts not found in estimate
        - matching_parts: Parts that appear in both
        - similarity_score: Overall similarity score (0-1)
    """
    # Normalize expected parts (handle None values and convert to lowercase)
    expected_parts = {(part or '').lower().strip() for part in (expected or [])}
    expected_parts = {p for p in expected_parts if p}  # Remove empty strings
    
    # Extract and normalize parts from estimate items
    actual_parts = {(item.get('part') or '').lower().strip() 
                   for item in (actual or [])}
    actual_parts = {p for p in actual_parts if p}  # Remove empty strings
    
    # Calculate differences
    extra_in_estimate = sorted(list(actual_parts - expected_parts))
    missing_from_estimate = sorted(list(expected_parts - actual_parts))
    matching_parts = sorted(list(expected_parts & actual_parts))
    
    # Calculate similarity score
    if not expected_parts and not actual_parts:
        similarity_score = 1.0  # Both empty
    elif not expected_parts or not actual_parts:
        similarity_score = 0.0  # One empty, one not
    else:
        similarity_score = len(matching_parts) / max(len(expected_parts), len(actual_parts))
    
    return {
        'extra_in_estimate': extra_in_estimate,
        'missing_from_estimate': missing_from_estimate,
        'matching_parts': matching_parts,
        'similarity_score': round(similarity_score, 3),
        'expected_count': len(expected_parts),
        'actual_count': len(actual_parts),
        'matching_count': len(matching_parts)
    }


def fuzzy_parts_match(expected: List[str], actual: List[Dict[str, Any]], 
                     threshold: float = 0.8) -> Dict[str, Any]:
    """
    Perform fuzzy matching between expected and actual parts to handle
    variations in part naming (e.g., 'bumper' vs 'front_bumper').
    
    Args:
        expected: List of expected parts from police report
        actual: List of estimate items
        threshold: Minimum similarity score for fuzzy match (0-1)
        
    Returns:
        Dict with fuzzy matching results
    """
    expected_parts = [(part or '').lower().strip() for part in (expected or [])]
    expected_parts = [p for p in expected_parts if p]
    
    actual_parts = [(item.get('part') or '').lower().strip() 
                   for item in (actual or [])]
    actual_parts = [p for p in actual_parts if p]
    
    fuzzy_matches = []
    unmatched_expected = []
    unmatched_actual = list(actual_parts)
    
    for expected_part in expected_parts:
        best_match = None
        best_score = 0
        
        for actual_part in actual_parts:
            if actual_part in unmatched_actual:
                score = SequenceMatcher(None, expected_part, actual_part).ratio()
                if score > best_score and score >= threshold:
                    best_match = actual_part
                    best_score = score
        
        if best_match:
            fuzzy_matches.append({
                'expected': expected_part,
                'actual': best_match,
                'similarity': round(best_score, 3)
            })
            unmatched_actual.remove(best_match)
        else:
            unmatched_expected.append(expected_part)
    
    return {
        'fuzzy_matches': fuzzy_matches,
        'unmatched_expected': unmatched_expected,
        'unmatched_actual': unmatched_actual,
        'match_rate': len(fuzzy_matches) / max(len(expected_parts), 1)
    }


def amount_comparison(estimate_total: float, baseline: float, 
                     policy_context: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Compare estimate total with expected baseline and provide analysis.
    
    Args:
        estimate_total: Total amount from garage estimate
        baseline: Expected baseline amount
        policy_context: Additional policy information for context
        
    Returns:
        Dict with amount comparison analysis
    """
    if baseline <= 0:
        return {
            'comparison': 'invalid_baseline',
            'ratio': None,
            'difference': None,
            'risk_level': 'unknown'
        }
    
    ratio = estimate_total / baseline
    difference = estimate_total - baseline
    
    # Determine risk level based on ratio
    if ratio <= 1.5:
        risk_level = 'low'
    elif ratio <= 2.0:
        risk_level = 'medium'
    elif ratio <= 3.0:
        risk_level = 'high'
    else:
        risk_level = 'critical'
    
    return {
        'estimate_total': estimate_total,
        'baseline': baseline,
        'ratio': round(ratio, 2),
        'difference': round(difference, 2),
        'percentage_over': round((ratio - 1) * 100, 1),
        'risk_level': risk_level,
        'is_suspicious': ratio > 2.5
    }


def timeline_analysis(incident_ts: Any, estimate_ts: Any, 
                     report_ts: Any = None) -> Dict[str, Any]:
    """
    Analyze timeline of events for potential anomalies.
    
    Args:
        incident_ts: Incident timestamp
        estimate_ts: Estimate timestamp
        report_ts: Report submission timestamp (optional)
        
    Returns:
        Dict with timeline analysis
    """
    from datetime import datetime
    
    def parse_timestamp(ts):
        if not ts:
            return None
        if isinstance(ts, str):
            try:
                return datetime.fromisoformat(ts.replace('Z', '+00:00'))
            except:
                return None
        return ts
    
    incident_dt = parse_timestamp(incident_ts)
    estimate_dt = parse_timestamp(estimate_ts)
    report_dt = parse_timestamp(report_ts)
    
    anomalies = []
    
    # Check if estimate is before incident
    if incident_dt and estimate_dt and estimate_dt < incident_dt:
        anomalies.append('estimate_before_incident')
    
    # Check for unusually quick estimate (same day as incident)
    if incident_dt and estimate_dt:
        time_diff = estimate_dt - incident_dt
        if time_diff.total_seconds() < 3600:  # Less than 1 hour
            anomalies.append('very_quick_estimate')
        elif time_diff.days == 0:
            anomalies.append('same_day_estimate')
    
    return {
        'incident_timestamp': incident_dt.isoformat() if incident_dt else None,
        'estimate_timestamp': estimate_dt.isoformat() if estimate_dt else None,
        'report_timestamp': report_dt.isoformat() if report_dt else None,
        'anomalies': anomalies,
        'has_timeline_issues': len(anomalies) > 0
    }


def generate_diff_report(claim_id: str, police: Dict[str, Any], 
                        estimate: Dict[str, Any], policy: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate a comprehensive difference report for human review.
    
    Args:
        claim_id: Claim identifier
        police: Police report document
        estimate: Garage estimate document
        policy: Policy document
        
    Returns:
        Dict with comprehensive analysis for human reviewers
    """
    # Parts analysis
    parts_analysis = parts_diff(
        police.get('parts_expected', []),
        estimate.get('items', [])
    )
    
    fuzzy_analysis = fuzzy_parts_match(
        police.get('parts_expected', []),
        estimate.get('items', [])
    )
    
    # Amount analysis
    premium = policy.get('premium', 200)
    vehicle_age = policy.get('vehicle_age_years', 5)
    baseline = (premium * 2) + (vehicle_age * 50)
    
    amount_analysis = amount_comparison(
        estimate.get('total_estimate', 0),
        baseline,
        policy
    )
    
    # Timeline analysis
    timeline = timeline_analysis(
        police.get('incident_ts'),
        estimate.get('estimate_ts')
    )
    
    # Summary flags
    red_flags = []
    if parts_analysis['extra_in_estimate']:
        red_flags.append(f"Unexpected parts: {', '.join(parts_analysis['extra_in_estimate'])}")
    if amount_analysis['is_suspicious']:
        red_flags.append(f"Amount {amount_analysis['percentage_over']}% over baseline")
    if timeline['has_timeline_issues']:
        red_flags.append(f"Timeline issues: {', '.join(timeline['anomalies'])}")
    
    return {
        'claim_id': claim_id,
        'parts_analysis': parts_analysis,
        'fuzzy_matching': fuzzy_analysis,
        'amount_analysis': amount_analysis,
        'timeline_analysis': timeline,
        'red_flags': red_flags,
        'overall_risk': 'high' if len(red_flags) >= 2 else 'medium' if red_flags else 'low',
        'generated_at': datetime.utcnow().isoformat()
    }
