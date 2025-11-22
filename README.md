# 🔍 SmartOps — Police Report ↔ Garage Estimate Fraud Detection

**Purpose:** Detect suspicious motor insurance claims by comparing Police Reports with Garage Estimates and historical policy/claim context, then route high-risk cases for review.

## 📊 Key Performance Indicators (KPIs)

- **Fraud Hit-Rate:** % of flagged claims later confirmed as fraudulent
- **Average Review Time:** Time taken to process flagged claims
- **Reduction in Leakage:** Estimated avoided payout from detected fraud
- **Processing Efficiency:** Claims processed per hour

## 🎯 Primary Outcomes

1. **Suspicion Score** per claim (0.0 - 1.0)
2. **Triage Queue** (n8n) for claims exceeding threshold
3. **Analyst Dashboard** (Streamlit) with explainable differences
4. **API Endpoints** for integration with existing systems

## 🧠 High-Level Detection Logic

The system uses rule-based scoring with the following components:

| Rule | Weight | Description |
|------|--------|-------------|
| **Parts Mismatch** | 0.35 | Parts/operations in estimate not consistent with police report |
| **Amount Spike** | 0.25 | Estimate ≫ predicted amount given impact/severity/history |
| **Sequence Anomaly** | 0.15 | Unusual event order (estimate before police report, etc.) |
| **History Pressure** | 0.15 | Claim clustering on same policy/driver/garage |
| **Document Quality** | 0.10 | Missing/altered sections, low OCR confidence |

## 🚀 Quick Start (Streamlit Dashboard)

### Prerequisites
- Python 3.10+
- MongoDB instance (local or cloud)
- Git

### 1. Clone and Setup
```bash
git clone <repository-url>
cd police-estimate-fraud

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Database Connection
```bash
cd streamlit
cp .streamlit/secrets.toml.example .streamlit/secrets.toml

# Edit secrets.toml with your MongoDB credentials
# MONGO_URI = "mongodb+srv://username:password@cluster.mongodb.net/"
# MONGO_DB = "insurance_lab"
```

### 3. Import Sample Data (Optional)
See [MongoDB Setup](#-mongodb-setup) section below.

### 4. Run Dashboard
```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## 🗄️ MongoDB Setup

### Create Database and Collections
```bash
# Connect to your MongoDB instance
mongosh "<your-mongo-uri>"

# Create database
use insurance_lab

# Collections will be created automatically when importing data
```

### Import Seed Data
```bash
# Navigate to project root
cd police-estimate-fraud

# Import all collections
mongoimport --uri "<MONGO_URI>" --db insurance_lab --collection claims --file mongodb/seed/claims_seed.json
mongoimport --uri "<MONGO_URI>" --db insurance_lab --collection reports_police --file mongodb/seed/reports_seed.json
mongoimport --uri "<MONGO_URI>" --db insurance_lab --collection estimates_garage --file mongodb/seed/estimates_seed.json
mongoimport --uri "<MONGO_URI>" --db insurance_lab --collection policies --file mongodb/seed/policies_seed.json
mongoimport --uri "<MONGO_URI>" --db insurance_lab --collection events --file mongodb/seed/events_seed.json
```

### Verify Import
```bash
mongosh "<your-mongo-uri>"
use insurance_lab
db.claims.countDocuments()  // Should return 2
db.reports_police.countDocuments()  // Should return 2
```

## 🔄 n8n Workflow Integration

### Import Workflow
1. Open your n8n instance
2. Go to **Workflows** → **Import from File**
3. Select `n8n/workflow_police_estimate_fraud.json`
4. Configure MongoDB credentials in the workflow nodes

### Webhook Endpoint
Once imported and activated, the workflow provides:

**Endpoint:** `POST /webhook/fraud/score`

**Request Body:**
```json
{
  "claim_id": "C-20001",
  "min_score": 0.7
}
```

**Response:**
```json
{
  "claim_id": "C-20001",
  "suspicion_score": 0.78,
  "flag_for_review": true,
  "risk_level": "CRITICAL",
  "action_required": "MANUAL_REVIEW"
}
```

### Test the Webhook
```bash
curl -X POST "https://your-n8n-instance.com/webhook/fraud/score" \
  -H "Content-Type: application/json" \
  -d '{"claim_id": "C-20001", "min_score": 0.7}'
```

## 💻 Cursor Development Guide

### Setup Development Environment
```bash
cd cursor

# Install dependencies
pip install -r requirements.txt

# The .cursor/rules file contains AI assistant guidelines
# Open workspace.code-workspace in Cursor IDE
```

### Project Structure
```
cursor/
├── .cursor/
│   └── rules                 # AI assistant guidelines
├── src/
│   ├── connectors/
│   │   └── mongo.py         # MongoDB connection utilities
│   ├── logic/
│   │   └── scoring.py       # Fraud detection scoring rules
│   ├── pipelines/
│   │   └── score_claim.py   # Data processing pipeline
│   ├── utils/
│   │   └── diff.py          # Comparison utilities
│   └── api/
│       └── serve.py         # FastAPI service
├── tests/
│   └── test_scoring.py      # Unit tests
└── requirements.txt
```

### Run API Server
```bash
cd cursor
uvicorn src.api.serve:app --reload --host 0.0.0.0 --port 8000
```

API Documentation: http://localhost:8000/docs

### Run Tests
```bash
cd cursor
python -m pytest tests/ -v
```

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | API information and status |
| `/health` | GET | Health check |
| `/score` | POST | Score a single claim |
| `/batch-score` | POST | Score multiple claims |
| `/diff` | POST | Generate difference analysis |
| `/validate-connection` | POST | Test database connection |

### Example API Usage
```bash
# Score a claim
curl -X POST "http://localhost:8000/score" \
  -H "Content-Type: application/json" \
  -d '{
    "mongo_uri": "mongodb://localhost:27017",
    "mongo_db": "insurance_lab",
    "claim_id": "C-20001",
    "threshold": 0.7
  }'
```

## 🐳 Docker Deployment

### Quick Start with Docker Compose
```bash
# Start all services (MongoDB, API, Dashboard)
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Services
- **MongoDB:** http://localhost:27017
- **API:** http://localhost:8000
- **Dashboard:** http://localhost:8501

## 📁 Data Model

### Collections

#### `claims`
- `claim_id` (string, PK)
- `policy_id` (string)
- `vehicle_vin` (string)
- `reported_at` (date)
- `claimed_amount` (number)
- `suspicion_score` (0–1)
- `status` (open/review/approved/rejected)

#### `reports_police`
- `claim_id` (string)
- `incident_ts` (date)
- `location` (string)
- `impact_side` (front/rear/left/right)
- `severity` (minor/moderate/severe)
- `narrative` (text)
- `parts_expected` (array of strings)
- `doc_quality_score` (0–1)

#### `estimates_garage`
- `claim_id` (string)
- `estimate_ts` (date)
- `garage_id` (string)
- `items` (array of {part, operation, qty, unit_price, subtotal})
- `total_estimate` (number)
- `images_present` (boolean)

#### `policies`
- `policy_id` (string, PK)
- `product` (string)
- `insured_id` (string)
- `tenure_months` (int)
- `premium` (number)
- `vehicle_age_years` (number)
- `past_claims_12m` (int)

#### `events`
- `claim_id` (string)
- `event` (string)
- `ts` (date)

## 🔧 Configuration

### Environment Variables
Copy `.env.example` to `.env` and configure:

```bash
# MongoDB
MONGO_URI=mongodb://localhost:27017
MONGO_DB=insurance_lab

# API
API_HOST=0.0.0.0
API_PORT=8000

# Scoring
DEFAULT_THRESHOLD=0.7
```

## 🧪 Testing

### Unit Tests
```bash
cd cursor
python -m pytest tests/ -v --cov=src
```

### Integration Tests
```bash
# Test with sample data
python src/pipelines/score_claim.py --uri "mongodb://localhost:27017" --db insurance_lab --claim-id C-20001 --dry-run
```

### Load Testing
```bash
# Test API performance
ab -n 100 -c 10 -T application/json -p test_payload.json http://localhost:8000/score
```

## 📈 Monitoring and Observability

### Health Checks
- **API:** `GET /health`
- **Streamlit:** `GET /_stcore/health`
- **MongoDB:** Connection validation in each service

### Metrics
- Processing time per claim
- Suspicion score distribution
- False positive/negative rates
- API response times

## 🔒 Security Considerations

- **Database Access:** Use read-only credentials where possible
- **API Authentication:** Implement API keys for production
- **Data Privacy:** Ensure PII is properly handled
- **Network Security:** Use VPNs/private networks for database access

See [SECURITY.md](SECURITY.md) for detailed security guidelines.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Workflow
1. Run tests: `python -m pytest`
2. Format code: `black src/ tests/`
3. Lint code: `pylint src/`
4. Update documentation as needed

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Troubleshooting

### Common Issues

**MongoDB Connection Failed**
```bash
# Check connection string
mongosh "<your-uri>"

# Verify network access
telnet <host> <port>
```

**Streamlit Secrets Not Found**
```bash
# Ensure secrets.toml exists
ls streamlit/.streamlit/secrets.toml

# Check file permissions
chmod 600 streamlit/.streamlit/secrets.toml
```

**API Import Errors**
```bash
# Check Python path
export PYTHONPATH=/path/to/cursor/src

# Verify dependencies
pip install -r requirements.txt
```

### Support

For issues and questions:
1. Check existing [Issues](../../issues)
2. Create a new issue with detailed description
3. Include logs and configuration (without sensitive data)

---

**Generated:** November 22, 2025  
**Version:** 1.0.0  
**Maintainer:** SmartOps Team
