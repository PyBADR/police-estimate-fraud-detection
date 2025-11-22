"""
Data processing pipeline for scoring claims in SmartOps Fraud Detection System.
Handles data joining, scoring computation, and database updates.
"""

import sys
import os
from typing import Dict, List, Any, Optional
from datetime import datetime

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from connectors.mongo import get_db, load_by_claim
from logic.scoring import suspicion_rules, format_scoring_result


def score_and_upsert(uri: str, dbname: str, claim_id: str, 
                    threshold: float = 0.7, dry_run: bool = False) -> Dict[str, Any]:
    """
    Complete pipeline to score a claim and update the database.
    
    Args:
        uri: MongoDB connection string
        dbname: Database name
        claim_id: Claim identifier to process
        threshold: Review threshold for flagging
        dry_run: If True, don't update database
        
    Returns:
        Dict[str, Any]: Scoring results and processing status
        
    Raises:
        Exception: If database operations fail
    """
    try:
        # Step 1: Connect to database
        db = get_db(uri, dbname)
        
        # Step 2: Load all related data for the claim
        claim, police, estimate, policy, events = load_by_claim(db, claim_id)
        
        # Step 3: Validate that we have minimum required data
        validation_result = validate_claim_data(claim, police, estimate, policy)
        if not validation_result['valid']:
            return {
                'status': 'error',
                'claim_id': claim_id,
                'error': validation_result['error'],
                'missing_data': validation_result['missing']
            }
        
        # Step 4: Calculate suspicion score
        score, reasons = suspicion_rules(police, estimate, claim, policy, events)
        
        # Step 5: Format results
        result = format_scoring_result(claim_id, score, reasons, threshold)
        
        # Step 6: Update database (unless dry run)
        if not dry_run:
            update_result = update_claim_score(db, claim_id, score, reasons, threshold)
            result['database_updated'] = update_result['success']
            if not update_result['success']:
                result['update_error'] = update_result['error']
        else:
            result['database_updated'] = False
            result['dry_run'] = True
        
        result['status'] = 'success'
        result['data_summary'] = get_data_summary(claim, police, estimate, policy, events)
        
        return result
        
    except Exception as e:
        return {
            'status': 'error',
            'claim_id': claim_id,
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }


def validate_claim_data(claim: Dict[str, Any], police: Dict[str, Any], 
                       estimate: Dict[str, Any], policy: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate that we have sufficient data to perform scoring.
    
    Args:
        claim: Claim document
        police: Police report document
        estimate: Garage estimate document
        policy: Policy document
        
    Returns:
        Dict[str, Any]: Validation result with status and missing data info
    """
    missing = []
    
    # Check for essential claim data
    if not claim:
        missing.append('claim_document')
    elif not claim.get('claim_id'):
        missing.append('claim_id')
    
    # Check for police report data
    if not police:
        missing.append('police_report')
    elif not police.get('incident_ts'):
        missing.append('incident_timestamp')
    
    # Check for estimate data
    if not estimate:
        missing.append('garage_estimate')
    elif not estimate.get('items'):
        missing.append('estimate_items')
    
    # Policy data is helpful but not critical
    if not policy:
        missing.append('policy_data (warning)')
    
    valid = len([m for m in missing if 'warning' not in m]) == 0
    
    return {
        'valid': valid,
        'missing': missing,
        'error': f"Missing required data: {', '.join(missing)}" if not valid else None
    }


def update_claim_score(db, claim_id: str, score: float, reasons: List[str], 
                      threshold: float) -> Dict[str, Any]:
    """
    Update the claims collection with new suspicion score and metadata.
    
    Args:
        db: Database instance
        claim_id: Claim identifier
        score: Calculated suspicion score
        reasons: List of reasons for the score
        threshold: Review threshold used
        
    Returns:
        Dict[str, Any]: Update operation result
    """
    try:
        update_doc = {
            'suspicion_score': round(score, 3),
            'suspicion_reasons': reasons,
            'last_scored_at': datetime.utcnow(),
            'review_threshold': threshold,
            'flag_for_review': score >= threshold
        }
        
        result = db['claims'].update_one(
            {'claim_id': claim_id},
            {'$set': update_doc},
            upsert=False
        )
        
        return {
            'success': result.modified_count > 0,
            'matched_count': result.matched_count,
            'modified_count': result.modified_count
        }
        
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def get_data_summary(claim: Dict[str, Any], police: Dict[str, Any], 
                    estimate: Dict[str, Any], policy: Dict[str, Any], 
                    events: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Generate a summary of the data used for scoring.
    
    Returns:
        Dict[str, Any]: Data summary for debugging/audit purposes
    """
    return {
        'claim_amount': claim.get('claimed_amount'),
        'incident_date': police.get('incident_ts'),
        'estimate_date': estimate.get('estimate_ts'),
        'estimate_total': estimate.get('total_estimate'),
        'parts_expected': police.get('parts_expected', []),
        'parts_in_estimate': [item.get('part') for item in estimate.get('items', [])],
        'policy_premium': policy.get('premium'),
        'vehicle_age': policy.get('vehicle_age_years'),
        'past_claims': policy.get('past_claims_12m'),
        'doc_quality': police.get('doc_quality_score'),
        'events_count': len(events)
    }


def batch_score_claims(uri: str, dbname: str, claim_ids: List[str], 
                      threshold: float = 0.7, dry_run: bool = False) -> Dict[str, Any]:
    """
    Process multiple claims in batch.
    
    Args:
        uri: MongoDB connection string
        dbname: Database name
        claim_ids: List of claim identifiers
        threshold: Review threshold
        dry_run: If True, don't update database
        
    Returns:
        Dict[str, Any]: Batch processing results
    """
    results = []
    errors = []
    
    for claim_id in claim_ids:
        try:
            result = score_and_upsert(uri, dbname, claim_id, threshold, dry_run)
            if result['status'] == 'success':
                results.append(result)
            else:
                errors.append(result)
        except Exception as e:
            errors.append({
                'claim_id': claim_id,
                'error': str(e),
                'status': 'error'
            })
    
    return {
        'total_processed': len(claim_ids),
        'successful': len(results),
        'failed': len(errors),
        'results': results,
        'errors': errors,
        'timestamp': datetime.utcnow().isoformat()
    }


if __name__ == '__main__':
    # Example usage
    import argparse
    
    parser = argparse.ArgumentParser(description='Score claims for fraud detection')
    parser.add_argument('--uri', required=True, help='MongoDB connection string')
    parser.add_argument('--db', required=True, help='Database name')
    parser.add_argument('--claim-id', required=True, help='Claim ID to process')
    parser.add_argument('--threshold', type=float, default=0.7, help='Review threshold')
    parser.add_argument('--dry-run', action='store_true', help='Don\'t update database')
    
    args = parser.parse_args()
    
    result = score_and_upsert(args.uri, args.db, args.claim_id, args.threshold, args.dry_run)
    print(f"Result: {result}")