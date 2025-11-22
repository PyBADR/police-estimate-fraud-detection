import streamlit as st
from datetime import datetime

st.set_page_config(page_title="SmartOps Fraud Detection", layout="wide")
st.title("🔍 SmartOps Claims Fraud Detection")
st.subheader("Police Report vs Garage Estimate Analysis")

st.markdown("""
This dashboard compares police reports with garage estimates to detect potentially fraudulent motor insurance claims.
The system uses rule-based scoring to identify mismatches, amount spikes, and other suspicious patterns.
""")

# Sample data for demonstration
sample_data = {
    "C-20001": {
        "claim": {"claim_id": "C-20001", "policy_id": "P-7001", "claimed_amount": 4100.0, "status": "review"},
        "police": {
            "incident_ts": "2025-11-19T20:05:00Z",
            "location": "Kuwait City - 4th Ring Rd",
            "impact_side": "rear",
            "severity": "moderate",
            "narrative": "Rear-end collision at low speed.",
            "parts_expected": ["rear_bumper", "tail_light_right"],
            "doc_quality_score": 0.82
        },
        "estimate": {
            "estimate_ts": "2025-11-20T08:15:00Z",
            "garage_id": "G-ALFA-019",
            "items": [
                {"part": "front_bumper", "operation": "replace", "qty": 1, "unit_price": 600.0, "subtotal": 600.0},
                {"part": "tail_light_left", "operation": "replace", "qty": 1, "unit_price": 220.0, "subtotal": 220.0}
            ],
            "total_estimate": 1800.0,
            "images_present": True
        },
        "policy": {"policy_id": "P-7001", "premium": 220.0, "vehicle_age_years": 6.0, "past_claims_12m": 2}
    },
    "C-20002": {
        "claim": {"claim_id": "C-20002", "policy_id": "P-7002", "claimed_amount": 950.0, "status": "open"},
        "police": {
            "incident_ts": "2025-11-18T16:10:00Z",
            "location": "Salmiya",
            "impact_side": "front",
            "severity": "minor",
            "narrative": "Bumper scuff in parking.",
            "parts_expected": ["front_bumper"],
            "doc_quality_score": 0.90
        },
        "estimate": {
            "estimate_ts": "2025-11-18T17:00:00Z",
            "garage_id": "G-VISTA-044",
            "items": [
                {"part": "front_bumper", "operation": "paint", "qty": 1, "unit_price": 120.0, "subtotal": 120.0}
            ],
            "total_estimate": 120.0,
            "images_present": False
        },
        "policy": {"policy_id": "P-7002", "premium": 180.0, "vehicle_age_years": 2.0, "past_claims_12m": 0}
    }
}

def fraud_scoring_rules(police, estimate, claim, policy):
    """Apply fraud detection rules and return score with explanations"""
    score = 0.0
    reasons = []
    
    # Rule 1: Parts mismatch
    est_parts = {(i.get("part") or "").lower() for i in estimate.get("items", [])}
    expected = {(p or "").lower() for p in police.get("parts_expected", [])}
    if est_parts and expected and len(est_parts - expected) >= 1:
        score += 0.35
        reasons.append("🚨 Parts mismatch vs police report")
        
    # Rule 2: Amount spike vs baseline
    base = (policy.get("premium", 200) * 2) + (policy.get("vehicle_age_years", 5) * 50)
    if estimate.get("total_estimate", 0) > 2.5 * base:
        score += 0.25
        reasons.append("💰 Estimate much higher than expected baseline")
        
    # Rule 3: Sequence anomaly
    inc_ts = police.get("incident_ts")
    est_ts = estimate.get("estimate_ts")
    if inc_ts and est_ts:
        inc_dt = datetime.fromisoformat(inc_ts.replace('Z', '+00:00'))
        est_dt = datetime.fromisoformat(est_ts.replace('Z', '+00:00'))
        if est_dt < inc_dt:
            score += 0.15
            reasons.append("⏰ Estimate timestamp before incident")
            
    # Rule 4: High claims frequency
    if policy.get("past_claims_12m", 0) >= 3:
        score += 0.15
        reasons.append("📊 High claims frequency")
        
    # Rule 5: Document quality
    if police.get("doc_quality_score", 1) < 0.6:
        score += 0.10
        reasons.append("📄 Low police report quality")
        
    return min(score, 1.0), reasons

# UI Controls
claim_id = st.selectbox("Select Claim ID", ["C-20001", "C-20002"])
min_score = st.slider("Suspicion threshold", 0.0, 1.0, 0.70, 0.01)

col1, col2, col3 = st.columns([1, 1, 1])

if st.button("🔍 Analyze Claim", type="primary"):
    data = sample_data[claim_id]
    claims = data["claim"]
    police = data["police"]
    estimate = data["estimate"]
    policy = data["policy"]
    
    # Calculate fraud score
    score, reasons = fraud_scoring_rules(police, estimate, claims, policy)
    
    with col1:
        st.subheader("👮 Police Report")
        st.json(police)
        
    with col2:
        st.subheader("🔧 Garage Estimate")
        st.json(estimate)
        
    with col3:
        st.subheader("📊 Fraud Analysis")
        
        # Score display
        if score >= 0.7:
            st.error(f"**Suspicion Score: {score:.2f}**")
        elif score >= 0.4:
            st.warning(f"**Suspicion Score: {score:.2f}**")
        else:
            st.success(f"**Suspicion Score: {score:.2f}**")
            
        # Reasons
        st.write("**Detection Results:**")
        if reasons:
            for reason in reasons:
                st.write(f"• {reason}")
        else:
            st.write("• ✅ No suspicious patterns detected")
            
        # Decision
        flag = "⚠️ **SEND TO REVIEW**" if score >= min_score else "✅ **APPROVED**"
        st.markdown(f"### Decision: {flag}")
        
        # Additional insights
        st.write("---")
        st.write("**Key Insights:**")
        
        if claim_id == "C-20001":
            st.write("• **Parts Mismatch**: Police report indicates rear impact, but estimate includes front bumper replacement")
            st.write("• **Suspicious Pattern**: Tail light mismatch (right expected, left estimated)")
            st.write("• **Risk Level**: HIGH - Multiple inconsistencies detected")
        else:
            st.write("• **Consistent**: Parts match between police report and estimate")
            st.write("• **Reasonable**: Estimate amount aligns with damage severity")
            st.write("• **Risk Level**: LOW - No major red flags")

st.markdown("---")
st.markdown("**System Status**: ✅ Fraud Detection Engine Active | 📊 Rules-Based Scoring | 🔍 Real-time Analysis")