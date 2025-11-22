"""
Streamlit Dashboard for SmartOps Claims Fraud Detection System.
Provides interactive interface for analyzing police reports vs garage estimates.
"""

import streamlit as st
import pymongo
import pandas as pd
from datetime import datetime
import json
from typing import Dict, Any, List

# Page configuration
st.set_page_config(
    page_title="SmartOps Fraud Detection",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
.metric-card {
    background-color: #f0f2f6;
    padding: 1rem;
    border-radius: 0.5rem;
    border-left: 4px solid #ff6b6b;
}
.success-card {
    background-color: #d4edda;
    padding: 1rem;
    border-radius: 0.5rem;
    border-left: 4px solid #28a745;
}
.warning-card {
    background-color: #fff3cd;
    padding: 1rem;
    border-radius: 0.5rem;
    border-left: 4px solid #ffc107;
}
</style>
""", unsafe_allow_html=True)

# Title and description
st.title("🔍 SmartOps Claims Fraud Detection")
st.markdown("""
**Police Report vs Garage Estimate Analysis**

This dashboard compares police reports with garage estimates to detect potentially fraudulent motor insurance claims.
The system uses rule-based scoring to identify mismatches, amount spikes, and other suspicious patterns.
""")

# Sidebar configuration
st.sidebar.header("🔧 Configuration")

# Database connection
uri = st.secrets.get("MONGO_URI", "")
db_name = st.secrets.get("MONGO_DB", "insurance_lab")

if not uri:
    st.sidebar.error("⚠️ MongoDB URI not configured. Please set MONGO_URI in .streamlit/secrets.toml")
    st.stop()

@st.cache_resource
def get_db():
    """Get MongoDB database connection with caching."""
    try:
        client = pymongo.MongoClient(uri)
        # Test connection
        client.admin.command('ping')
        return client[db_name]
    except Exception as e:
        st.error(f"Failed to connect to MongoDB: {str(e)}")
        return None

db = get_db()

if not db:
    st.stop()

# Connection status
st.sidebar.success("✅ Connected to MongoDB")

# Main interface
claim_id = st.sidebar.text_input("🔍 Claim ID", value="C-20001", help="Enter the claim ID to analyze")
min_score = st.sidebar.slider(
    "⚖️ Suspicion Threshold", 
    min_value=0.0, 
    max_value=1.0, 
    value=0.70, 
    step=0.01,
    help="Claims above this threshold will be flagged for review"
)

# Analysis button
analyze_button = st.sidebar.button("🔍 Analyze Claim", type="primary")

# Auto-refresh option
auto_refresh = st.sidebar.checkbox("🔄 Auto-refresh (30s)", value=False)

if auto_refresh:
    import time
    time.sleep(30)
    st.rerun()

# Main content area
if analyze_button and db:
    with st.spinner("Loading and analyzing claim data..."):
        # Load all related documents
        claim = db["claims"].find_one({"claim_id": claim_id}) or {}
        police = db["reports_police"].find_one({"claim_id": claim_id}) or {}
        estimate = db["estimates_garage"].find_one({"claim_id": claim_id}) or {}
        policy = db["policies"].find_one({"policy_id": claim.get("policy_id")}) or {}
        events = list(db["events"].find({"claim_id": claim_id}))
        
        if not claim:
            st.error(f"❌ Claim {claim_id} not found in database")
        else:
            # Implement inline scoring logic (matching the main scoring.py logic)
            def calculate_suspicion_score():
                score = 0.0
                reasons = []
                
                # Rule 1: Parts mismatch
                est_parts = {(item.get("part") or "").lower().strip() 
                           for item in estimate.get("items", [])}
                expected_parts = {(part or "").lower().strip() 
                                for part in police.get("parts_expected", [])}
                
                est_parts = {p for p in est_parts if p}
                expected_parts = {p for p in expected_parts if p}
                
                if est_parts and expected_parts:
                    unexpected_parts = est_parts - expected_parts
                    if len(unexpected_parts) >= 1:
                        score += 0.35
                        reasons.append(f"Parts mismatch: {', '.join(unexpected_parts)}")
                
                # Rule 2: Amount spike
                premium = policy.get("premium", 200)
                vehicle_age = policy.get("vehicle_age_years", 5)
                baseline = (premium * 2) + (vehicle_age * 50)
                actual_estimate = estimate.get("total_estimate", 0)
                
                if actual_estimate > 2.5 * baseline:
                    score += 0.25
                    reasons.append(f"Estimate ({actual_estimate}) >> baseline ({baseline:.0f})")
                
                # Rule 3: Sequence anomaly
                inc_ts = police.get("incident_ts")
                est_ts = estimate.get("estimate_ts")
                if inc_ts and est_ts and est_ts < inc_ts:
                    score += 0.15
                    reasons.append("Estimate before incident")
                
                # Rule 4: History pressure
                if policy.get("past_claims_12m", 0) >= 3:
                    score += 0.15
                    reasons.append("High claims frequency")
                
                # Rule 5: Document quality
                if police.get("doc_quality_score", 1) < 0.6:
                    score += 0.10
                    reasons.append("Low police doc quality")
                
                return min(score, 1.0), reasons
            
            score, reasons = calculate_suspicion_score()
            
            # Display results in columns
            col1, col2, col3 = st.columns([1, 1, 1])
            
            with col1:
                st.subheader("👮 Police Report")
                if police:
                    st.json({
                        "incident_date": str(police.get("incident_ts", "N/A")),
                        "location": police.get("location", "N/A"),
                        "impact_side": police.get("impact_side", "N/A"),
                        "severity": police.get("severity", "N/A"),
                        "narrative": police.get("narrative", "N/A"),
                        "parts_expected": police.get("parts_expected", []),
                        "doc_quality_score": police.get("doc_quality_score", "N/A")
                    })
                else:
                    st.warning("⚠️ No police report found")
            
            with col2:
                st.subheader("🔧 Garage Estimate")
                if estimate:
                    st.json({
                        "estimate_date": str(estimate.get("estimate_ts", "N/A")),
                        "garage_id": estimate.get("garage_id", "N/A"),
                        "total_estimate": estimate.get("total_estimate", 0),
                        "items": estimate.get("items", []),
                        "images_present": estimate.get("images_present", False)
                    })
                else:
                    st.warning("⚠️ No garage estimate found")
            
            with col3:
                st.subheader("📊 Analysis Results")
                
                # Score display with color coding
                if score >= 0.7:
                    st.markdown(f"<div class='metric-card'><h2>🚨 {score:.3f}</h2><p>Suspicion Score</p></div>", unsafe_allow_html=True)
                elif score >= 0.5:
                    st.markdown(f"<div class='warning-card'><h2>⚠️ {score:.3f}</h2><p>Suspicion Score</p></div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<div class='success-card'><h2>✅ {score:.3f}</h2><p>Suspicion Score</p></div>", unsafe_allow_html=True)
                
                # Risk level
                if score < 0.3:
                    risk_level = "🟢 LOW"
                elif score < 0.5:
                    risk_level = "🟡 MEDIUM"
                elif score < 0.7:
                    risk_level = "🟠 HIGH"
                else:
                    risk_level = "🔴 CRITICAL"
                
                st.metric("Risk Level", risk_level)
                
                # Decision
                flag = "⚠️ SEND TO REVIEW" if score >= min_score else "✅ LOOKS OK"
                decision_color = "red" if score >= min_score else "green"
                st.markdown(f"**Decision:** <span style='color: {decision_color}'>{flag}</span>", unsafe_allow_html=True)
                
                # Reasons
                if reasons:
                    st.subheader("📋 Reasons")
                    for i, reason in enumerate(reasons, 1):
                        st.write(f"{i}. {reason}")
                else:
                    st.success("✅ No suspicious patterns detected")
            
            # Additional details section
            st.markdown("---")
            st.subheader("📈 Detailed Analysis")
            
            detail_col1, detail_col2 = st.columns(2)
            
            with detail_col1:
                st.subheader("💰 Financial Analysis")
                if policy and estimate:
                    premium = policy.get("premium", 200)
                    vehicle_age = policy.get("vehicle_age_years", 5)
                    baseline = (premium * 2) + (vehicle_age * 50)
                    actual = estimate.get("total_estimate", 0)
                    
                    st.metric("Policy Premium", f"${premium:.2f}")
                    st.metric("Vehicle Age", f"{vehicle_age} years")
                    st.metric("Expected Baseline", f"${baseline:.2f}")
                    st.metric("Actual Estimate", f"${actual:.2f}")
                    
                    if baseline > 0:
                        ratio = actual / baseline
                        st.metric("Estimate Ratio", f"{ratio:.2f}x")
            
            with detail_col2:
                st.subheader("📅 Timeline Analysis")
                if police and estimate:
                    inc_date = police.get("incident_ts")
                    est_date = estimate.get("estimate_ts")
                    
                    st.write(f"**Incident Date:** {inc_date}")
                    st.write(f"**Estimate Date:** {est_date}")
                    
                    if inc_date and est_date:
                        if est_date < inc_date:
                            st.error("🚨 Estimate created before incident!")
                        else:
                            st.success("✅ Timeline looks normal")
            
            # Parts comparison
            st.subheader("🔧 Parts Comparison")
            parts_col1, parts_col2 = st.columns(2)
            
            with parts_col1:
                st.write("**Expected (Police Report):**")
                expected_parts = police.get("parts_expected", [])
                if expected_parts:
                    for part in expected_parts:
                        st.write(f"• {part}")
                else:
                    st.write("No parts listed")
            
            with parts_col2:
                st.write("**Actual (Estimate):**")
                estimate_items = estimate.get("items", [])
                if estimate_items:
                    for item in estimate_items:
                        part = item.get("part", "Unknown")
                        operation = item.get("operation", "Unknown")
                        cost = item.get("subtotal", 0)
                        st.write(f"• {part} ({operation}) - ${cost:.2f}")
                else:
                    st.write("No items listed")

else:
    # Default view when no analysis is running
    st.info("👈 Enter a Claim ID in the sidebar and click 'Analyze Claim' to get started")
    
    # Show some sample data or statistics
    if db:
        st.subheader("📊 Database Statistics")
        
        try:
            stats_col1, stats_col2, stats_col3, stats_col4 = st.columns(4)
            
            with stats_col1:
                claims_count = db["claims"].count_documents({})
                st.metric("Total Claims", claims_count)
            
            with stats_col2:
                police_count = db["reports_police"].count_documents({})
                st.metric("Police Reports", police_count)
            
            with stats_col3:
                estimates_count = db["estimates_garage"].count_documents({})
                st.metric("Garage Estimates", estimates_count)
            
            with stats_col4:
                high_risk_count = db["claims"].count_documents({"suspicion_score": {"$gte": 0.7}})
                st.metric("High Risk Claims", high_risk_count)
                
        except Exception as e:
            st.error(f"Error loading statistics: {str(e)}")
        
        # Sample claims table
        st.subheader("📋 Recent Claims")
        try:
            recent_claims = list(db["claims"].find().sort("reported_at", -1).limit(10))
            if recent_claims:
                df = pd.DataFrame(recent_claims)
                # Clean up the dataframe for display
                display_columns = ["claim_id", "claimed_amount", "suspicion_score", "status"]
                available_columns = [col for col in display_columns if col in df.columns]
                if available_columns:
                    st.dataframe(df[available_columns], use_container_width=True)
            else:
                st.info("No claims found in database")
        except Exception as e:
            st.error(f"Error loading recent claims: {str(e)}")

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
<small>SmartOps Claims Fraud Detection System v1.0 | Built with Streamlit</small>
</div>
""", unsafe_allow_html=True)
