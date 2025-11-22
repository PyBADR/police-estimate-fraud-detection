"""
Fraud detection scoring logic for SmartOps Claims System.
Implements rule-based suspicion scoring comparing police reports with garage estimates.
"""

from typing import Dict, List, Tuple, Any
from datetime import datetime


def suspicion_rules(police: Dict[str, Any], estimate: Dict[str, Any], 
                   claim: Dict[str, Any], policy: Dict[str, Any], 
                   events: List[Dict[str, Any]]) -> Tuple[float, List[str]]:
    """
    Calculate suspicion score based on rule-based analysis.
    
    Args:
        police: Police report document
        estimate: Garage estimate document
        claim: Claim document
        policy: Policy document
        events: List of event documents
        
    Returns:
        Tuple[float, List[str]]: (suspicion_score, list_of_reasons)
        
    Scoring Rules:
    - Parts mismatch (0.35): Parts in estimate not consistent with police report
    - Amount spike (0.25): Estimate much higher than expected baseline
    - Sequence anomaly (0.15): Estimate timestamp before incident
    - History pressure (0.15): High claims frequency
    - Document quality (0.10): Low police report quality
    """
    score = 0.0
    reasons = []
    
    # Rule 1: Parts mismatch (0.35 points)
    est_parts = {(item.get('part') or '').lower().strip() 
                 for item in estimate.get('items', [])}
    expected_parts = {(part or '').lower().strip() 
                     for part in police.get('parts_expected', [])}
    
    # Remove empty strings
    est_parts = {p for p in est_parts if p}
    expected_parts = {p for p in expected_parts if p}
    
    if est_parts and expected_parts:
        # Check for parts in estimate that are not expected from police report
        unexpected_parts = est_parts - expected_parts
        if len(unexpected_parts) >= 1:
            score += 0.35
            reasons.append(f"Parts mismatch vs police report: {', '.join(unexpected_parts)}")
    
    # Rule 2: Amount spike vs context (0.25 points)
    premium = policy.get('premium', 200)
    vehicle_age = policy.get('vehicle_age_years', 5)
    
    # Simple baseline calculation: (premium * 2) + (vehicle_age * 50)
    baseline_estimate = (premium * 2) + (vehicle_age * 50)
    actual_estimate = estimate.get('total_estimate', 0)
    
    if actual_estimate > 2.5 * baseline_estimate:
        score += 0.25
        reasons.append(f"Estimate ({actual_estimate}) much higher than expected baseline ({baseline_estimate:.0f})")
    
    # Rule 3: Sequence anomaly (0.15 points)
    incident_ts = police.get('incident_ts')
    estimate_ts = estimate.get('estimate_ts')
    
    if incident_ts and estimate_ts:
        # Handle both datetime objects and ISO strings
        if isinstance(incident_ts, str):
            try:
                incident_ts = datetime.fromisoformat(incident_ts.replace('Z', '+00:00'))
            except:
                incident_ts = None
        if isinstance(estimate_ts, str):
            try:
                estimate_ts = datetime.fromisoformat(estimate_ts.replace('Z', '+00:00'))
            except:
                estimate_ts = None
                
        if incident_ts and estimate_ts and estimate_ts < incident_ts:
            score += 0.15
            reasons.append("Estimate timestamp before incident timestamp")
    
    # Rule 4: History pressure (0.15 points)
    past_claims = policy.get('past_claims_12m', 0)
    if past_claims >= 3:
        score += 0.15
        reasons.append(f"High claims frequency: {past_claims} claims in last 12 months")
    
    # Rule 5: Document quality (0.10 points)
    doc_quality = police.get('doc_quality_score', 1.0)
    if doc_quality < 0.6:
        score += 0.10
        reasons.append(f"Low police report quality score: {doc_quality:.2f}")
    
    # Cap score at 1.0
    final_score = min(score, 1.0)
    
    return final_score, reasons


def get_risk_level(score: float) -> str:
    """
    Convert numeric score to risk level category.
    
    Args:
        score: Suspicion score (0.0 to 1.0)
        
    Returns:
        str: Risk level (LOW, MEDIUM, HIGH, CRITICAL)
    """
    if score < 0.3:
        return "LOW"
    elif score < 0.5:
        return "MEDIUM"
    elif score < 0.7:
        return "HIGH"
    else:
        return "CRITICAL"


def should_flag_for_review(score: float, threshold: float = 0.7) -> bool:
    """
    Determine if claim should be flagged for manual review.
    
    Args:
        score: Suspicion score
        threshold: Review threshold (default 0.7)
        
    Returns:
        bool: True if should be reviewed
    """
    return score >= threshold


def format_scoring_result(claim_id: str, score: float, reasons: List[str], 
                         threshold: float = 0.7) -> Dict[str, Any]:
    """
    Format scoring results into a structured response.
    
    Args:
        claim_id: Claim identifier
        score: Suspicion score
        reasons: List of reasons for the score
        threshold: Review threshold
        
    Returns:
        Dict[str, Any]: Formatted scoring result
    """
    return {
        'claim_id': claim_id,
        'suspicion_score': round(score, 3),
        'risk_level': get_risk_level(score),
        'flag_for_review': should_flag_for_review(score, threshold),
        'reasons': reasons,
        'threshold_used': threshold,
        'timestamp': datetime.utcnow().isoformat()
    }
