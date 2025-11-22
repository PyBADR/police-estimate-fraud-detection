"""
FastAPI service for SmartOps Claims Fraud Detection System.
Provides REST API endpoints for scoring claims and retrieving analysis.
"""

import sys
import os
from typing import Dict, List, Any, Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from connectors.mongo import get_db, load_by_claim, validate_connection
from logic.scoring import suspicion_rules, format_scoring_result
from pipelines.score_claim import score_and_upsert, batch_score_claims
from utils.diff import generate_diff_report

# Initialize FastAPI app
app = FastAPI(
    title="SmartOps Claims Fraud Detection API",
    description="API for detecting suspicious motor insurance claims by comparing police reports with garage estimates",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models for request/response
class ScoreRequest(BaseModel):
    mongo_uri: str = Field(..., description="MongoDB connection string")
    mongo_db: str = Field(..., description="Database name")
    claim_id: str = Field(..., description="Claim ID to score")
    threshold: float = Field(0.7, description="Review threshold (0-1)", ge=0, le=1)
    dry_run: bool = Field(False, description="Don't update database if True")


class BatchScoreRequest(BaseModel):
    mongo_uri: str = Field(..., description="MongoDB connection string")
    mongo_db: str = Field(..., description="Database name")
    claim_ids: List[str] = Field(..., description="List of claim IDs to score")
    threshold: float = Field(0.7, description="Review threshold (0-1)", ge=0, le=1)
    dry_run: bool = Field(False, description="Don't update database if True")


class ConnectionRequest(BaseModel):
    mongo_uri: str = Field(..., description="MongoDB connection string")
    mongo_db: str = Field(..., description="Database name")


class DiffRequest(BaseModel):
    mongo_uri: str = Field(..., description="MongoDB connection string")
    mongo_db: str = Field(..., description="Database name")
    claim_id: str = Field(..., description="Claim ID for diff analysis")


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "service": "SmartOps Claims Fraud Detection API",
        "version": "1.0.0",
        "status": "active",
        "endpoints": {
            "/score": "Score a single claim",
            "/batch-score": "Score multiple claims",
            "/diff": "Generate difference report",
            "/health": "Health check",
            "/validate-connection": "Test database connection"
        },
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "fraud-detection-api"
    }


@app.post("/validate-connection")
async def validate_db_connection(request: ConnectionRequest):
    """
    Validate MongoDB connection and return database statistics.
    """
    try:
        result = validate_connection(request.mongo_uri, request.mongo_db)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/score")
async def score_claim(request: ScoreRequest):
    """
    Score a single claim for fraud detection.
    
    Returns suspicion score, reasons, and recommendation for review.
    """
    try:
        result = score_and_upsert(
            request.mongo_uri,
            request.mongo_db,
            request.claim_id,
            request.threshold,
            request.dry_run
        )
        
        if result['status'] == 'error':
            raise HTTPException(status_code=400, detail=result.get('error', 'Unknown error'))
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/batch-score")
async def batch_score_claims_endpoint(request: BatchScoreRequest):
    """
    Score multiple claims in batch.
    
    Useful for processing multiple claims at once.
    """
    try:
        if len(request.claim_ids) > 100:
            raise HTTPException(
                status_code=400, 
                detail="Maximum 100 claims allowed per batch request"
            )
        
        result = batch_score_claims(
            request.mongo_uri,
            request.mongo_db,
            request.claim_ids,
            request.threshold,
            request.dry_run
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/diff")
async def generate_diff_analysis(request: DiffRequest):
    """
    Generate detailed difference analysis between police report and garage estimate.
    
    Provides human-readable analysis for manual review.
    """
    try:
        # Connect to database and load data
        db = get_db(request.mongo_uri, request.mongo_db)
        claim, police, estimate, policy, events = load_by_claim(db, request.claim_id)
        
        if not claim:
            raise HTTPException(status_code=404, detail=f"Claim {request.claim_id} not found")
        
        # Generate comprehensive diff report
        diff_report = generate_diff_report(request.claim_id, police, estimate, policy)
        
        return diff_report
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/score/{claim_id}")
async def score_claim_get(
    claim_id: str,
    mongo_uri: str = Query(..., description="MongoDB connection string"),
    mongo_db: str = Query(..., description="Database name"),
    threshold: float = Query(0.7, description="Review threshold", ge=0, le=1),
    dry_run: bool = Query(False, description="Don't update database")
):
    """
    Score a claim using GET request (alternative to POST).
    """
    request = ScoreRequest(
        mongo_uri=mongo_uri,
        mongo_db=mongo_db,
        claim_id=claim_id,
        threshold=threshold,
        dry_run=dry_run
    )
    return await score_claim(request)


@app.get("/claims/{claim_id}/data")
async def get_claim_data(
    claim_id: str,
    mongo_uri: str = Query(..., description="MongoDB connection string"),
    mongo_db: str = Query(..., description="Database name")
):
    """
    Retrieve all data associated with a claim for inspection.
    """
    try:
        db = get_db(mongo_uri, mongo_db)
        claim, police, estimate, policy, events = load_by_claim(db, claim_id)
        
        if not claim:
            raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found")
        
        return {
            "claim_id": claim_id,
            "claim": claim,
            "police_report": police,
            "garage_estimate": estimate,
            "policy": policy,
            "events": events,
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def get_api_stats():
    """
    Get API usage statistics and system information.
    """
    return {
        "api_version": "1.0.0",
        "service_name": "SmartOps Claims Fraud Detection",
        "uptime_check": datetime.utcnow().isoformat(),
        "supported_operations": [
            "single_claim_scoring",
            "batch_claim_scoring",
            "difference_analysis",
            "data_retrieval"
        ],
        "scoring_rules": {
            "parts_mismatch": 0.35,
            "amount_spike": 0.25,
            "sequence_anomaly": 0.15,
            "history_pressure": 0.15,
            "document_quality": 0.10
        }
    }


if __name__ == "__main__":
    # Run the server
    uvicorn.run(
        "serve:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
