"""
MongoDB connector module for SmartOps Claims Fraud Detection System.
Provides database connection and data loading utilities.
"""

import os
from typing import Dict, List, Tuple, Any, Optional
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.collection import Collection


def get_db(uri: str, dbname: str) -> Database:
    """
    Establish connection to MongoDB and return database instance.
    
    Args:
        uri (str): MongoDB connection string
        dbname (str): Database name
        
    Returns:
        Database: MongoDB database instance
        
    Raises:
        Exception: If connection fails
    """
    try:
        client = MongoClient(uri)
        # Test connection
        client.admin.command('ping')
        return client[dbname]
    except Exception as e:
        raise Exception(f"Failed to connect to MongoDB: {str(e)}")


def load_by_claim(db: Database, claim_id: str) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]]]:
    """
    Load all related documents for a specific claim ID.
    
    Args:
        db (Database): MongoDB database instance
        claim_id (str): Claim identifier
        
    Returns:
        Tuple containing:
        - claim: Claims document
        - police: Police report document
        - estimate: Garage estimate document
        - policy: Policy document
        - events: List of event documents
    """
    # Load main claim document
    claim = db['claims'].find_one({'claim_id': claim_id}) or {}
    
    # Load police report
    police = db['reports_police'].find_one({'claim_id': claim_id}) or {}
    
    # Load garage estimate
    estimate = db['estimates_garage'].find_one({'claim_id': claim_id}) or {}
    
    # Load policy using policy_id from claim
    policy = {}
    if claim.get('policy_id'):
        policy = db['policies'].find_one({'policy_id': claim.get('policy_id')}) or {}
    
    # Load all events for this claim
    events = list(db['events'].find({'claim_id': claim_id}))
    
    return claim, police, estimate, policy, events


def get_collection_stats(db: Database) -> Dict[str, int]:
    """
    Get document counts for all collections.
    
    Args:
        db (Database): MongoDB database instance
        
    Returns:
        Dict[str, int]: Collection names and document counts
    """
    collections = ['claims', 'reports_police', 'estimates_garage', 'policies', 'events']
    stats = {}
    
    for collection_name in collections:
        try:
            count = db[collection_name].count_documents({})
            stats[collection_name] = count
        except Exception as e:
            stats[collection_name] = f"Error: {str(e)}"
    
    return stats


def validate_connection(uri: str, dbname: str) -> Dict[str, Any]:
    """
    Validate MongoDB connection and return status information.
    
    Args:
        uri (str): MongoDB connection string
        dbname (str): Database name
        
    Returns:
        Dict[str, Any]: Connection status and database information
    """
    try:
        db = get_db(uri, dbname)
        stats = get_collection_stats(db)
        
        return {
            'status': 'connected',
            'database': dbname,
            'collections': stats,
            'total_documents': sum(v for v in stats.values() if isinstance(v, int))
        }
    except Exception as e:
        return {
            'status': 'failed',
            'error': str(e)
        }
