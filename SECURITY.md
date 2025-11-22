# Security Policy

## Overview

The SmartOps Claims Fraud Detection System handles sensitive insurance data and requires careful security considerations. This document outlines security best practices and guidelines for deployment and usage.

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |

## Security Best Practices

### 1. Database Security

#### MongoDB Configuration
- **Use Authentication:** Always enable MongoDB authentication in production
- **Network Security:** Restrict database access to specific IP addresses
- **Encryption:** Enable encryption at rest and in transit
- **Read-Only Access:** Use read-only database users for dashboard and API where possible

```bash
# Example: Create read-only user
db.createUser({
  user: "fraud_readonly",
  pwd: "secure_password",
  roles: [{ role: "read", db: "insurance_lab" }]
})
```

#### Connection Strings
- Store connection strings in environment variables or secure vaults
- Never commit connection strings to version control
- Use connection string parameters for SSL/TLS: `?ssl=true&authSource=admin`

### 2. API Security

#### Authentication & Authorization
- Implement API key authentication for production deployments
- Use HTTPS/TLS for all API communications
- Implement rate limiting to prevent abuse
- Validate all input parameters

#### Example API Key Implementation
```python
from fastapi import HTTPException, Depends, Header

async def verify_api_key(x_api_key: str = Header()):
    if x_api_key != os.getenv("API_KEY"):
        raise HTTPException(status_code=401, detail="Invalid API key")
    return x_api_key

@app.post("/score")
async def score_claim(request: ScoreRequest, api_key: str = Depends(verify_api_key)):
    # Your endpoint logic here
    pass
```

### 3. Data Privacy

#### Personally Identifiable Information (PII)
- **Minimize Data:** Only store necessary data for fraud detection
- **Data Masking:** Mask or hash sensitive identifiers where possible
- **Access Logging:** Log all access to sensitive data
- **Data Retention:** Implement data retention policies

#### Sensitive Fields
The following fields should be treated as sensitive:
- `vehicle_vin` - Vehicle identification numbers
- `insured_id` - Customer identifiers
- `location` - Specific incident locations
- `narrative` - Free-text descriptions that may contain PII

### 4. Environment Security

#### Development Environment
- Use separate databases for development, testing, and production
- Never use production data in development environments
- Implement proper access controls for development systems

#### Production Environment
- Use container security scanning for Docker images
- Implement network segmentation
- Regular security updates for all dependencies
- Monitor for suspicious activities

### 5. Secrets Management

#### Environment Variables
```bash
# Good: Use environment variables
export MONGO_URI="mongodb+srv://user:pass@cluster.mongodb.net/"

# Bad: Hardcoded in source code
MONGO_URI = "mongodb+srv://user:pass@cluster.mongodb.net/"
```

#### Streamlit Secrets
```toml
# .streamlit/secrets.toml
# Ensure this file is in .gitignore
MONGO_URI = "your-secure-connection-string"
MONGO_DB = "insurance_lab"
```

#### File Permissions
```bash
# Secure secrets files
chmod 600 .streamlit/secrets.toml
chmod 600 .env
```

### 6. Logging and Monitoring

#### Security Logging
- Log all authentication attempts
- Log data access patterns
- Monitor for unusual scoring patterns
- Implement alerting for security events

#### Example Security Logging
```python
import logging

security_logger = logging.getLogger('security')

def log_data_access(user_id: str, claim_id: str, action: str):
    security_logger.info(f"User {user_id} performed {action} on claim {claim_id}")
```

### 7. Deployment Security

#### Docker Security
- Use official base images
- Run containers as non-root users
- Scan images for vulnerabilities
- Keep base images updated

```dockerfile
# Example: Run as non-root user
RUN adduser --disabled-password --gecos '' appuser
USER appuser
```

#### Network Security
- Use private networks for inter-service communication
- Implement proper firewall rules
- Use VPN for remote access
- Enable HTTPS/TLS for all web interfaces

### 8. Third-Party Integrations

#### n8n Workflows
- Secure webhook endpoints with authentication
- Validate all incoming webhook data
- Use HTTPS for webhook URLs
- Implement webhook signature verification

#### External APIs
- Use API keys or OAuth for authentication
- Implement proper error handling to avoid information leakage
- Use connection timeouts and retries

## Vulnerability Reporting

### Reporting Security Issues

If you discover a security vulnerability, please report it responsibly:

1. **Do NOT** create a public GitHub issue
2. Email security concerns to: [security@yourcompany.com]
3. Include detailed information about the vulnerability
4. Allow reasonable time for response before public disclosure

### Response Process

1. **Acknowledgment:** We will acknowledge receipt within 24 hours
2. **Investigation:** Security team will investigate within 72 hours
3. **Resolution:** Critical issues will be patched within 7 days
4. **Disclosure:** Coordinated disclosure after fix is deployed

## Security Checklist

### Pre-Deployment
- [ ] All secrets stored in environment variables or secure vaults
- [ ] Database authentication enabled
- [ ] API authentication implemented
- [ ] HTTPS/TLS configured
- [ ] Input validation implemented
- [ ] Security logging configured
- [ ] Container security scanning completed
- [ ] Network security rules configured

### Post-Deployment
- [ ] Monitor security logs regularly
- [ ] Keep all dependencies updated
- [ ] Regular security assessments
- [ ] Backup and disaster recovery tested
- [ ] Access reviews conducted quarterly

## Compliance Considerations

### Data Protection Regulations
- **GDPR:** Ensure proper consent and data subject rights
- **CCPA:** Implement data deletion and access rights
- **Industry Standards:** Follow insurance industry security standards

### Audit Requirements
- Maintain audit logs for all data access
- Implement data lineage tracking
- Regular compliance assessments
- Document security procedures

## Security Updates

This security policy will be reviewed and updated regularly. Check back for the latest security guidelines and best practices.

**Last Updated:** November 22, 2025  
**Version:** 1.0.0
