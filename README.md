# ☁️ CloudCostBot(Cloud Cost Intelligence) Dashboard

> An automated AWS cost monitoring system that detects spending anomalies,
> visualizes multi-service cost trends, and delivers weekly Slack digests —
> built entirely with Python, AWS serverless, and Terraform IaC.

[![CI/CD Pipeline](https://github.com/MihirShrivaastav/cloud-cost-intelligence/actions/workflows/ci.yml/badge.svg)](https://github.com/MihirShrivaastav/cloud-cost-intelligence/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)](https://python.org)
[![AWS](https://img.shields.io/badge/AWS-Lambda%20%7C%20S3%20%7C%20EventBridge-orange?logo=amazonaws)](https://aws.amazon.com)
[![Terraform](https://img.shields.io/badge/IaC-Terraform-purple?logo=terraform)](https://terraform.io)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-red?logo=streamlit)](https://cloud-cost-intelligence-xwekuc44vmyhfixgbegi4a.streamlit.app)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

---

## 🔴 Live Demo

**[→ Open Dashboard](https://cloud-cost-intelligence-xwekuc44vmyhfixgbegi4a.streamlit.app)**

![Dashboard Preview](assets/dashboard.png)

---

## 📌 Problem Statement

Engineering teams are routinely surprised by AWS bills. Cost anomalies —
a runaway EC2 instance, an accidental public S3 bucket, a forgotten RDS
snapshot — go unnoticed until the monthly invoice arrives. By then,
thousands of dollars may already be wasted.

**This system solves that** by continuously monitoring AWS spend,
detecting statistical anomalies before humans notice, and proactively
alerting the team every Monday morning via Slack.

---

## ✨ Key Results

| Metric | Value |
|---|---|
| Services monitored | 7 AWS services |
| Data analyzed | 90 days of daily cost data |
| Anomalies detected | 6 cost spikes flagged (3 critical P1) |
| Largest spike caught | Amazon S3 — z-score 18.92 (1,792% above normal) |
| Alert delivery | Automated Slack digest every Monday 9 AM UTC |
| Infrastructure cost | ~$0/month (100% AWS free tier) |
| Test coverage | 73% (28 tests, 0 failures) |
| Deployment | One command — `terraform apply` |

---

## 🏗️ Architecture
┌─────────────────────────────────────────────────────────┐

│                    SCHEDULED PIPELINE                   │

│                                                         │

│  EventBridge          Lambda              S3 Bucket     │

│  (Mon 9AM UTC)  ───►  (Python)   ───►   (Cost JSON)     │

│                          │                              │

│                          ▼                              │

│                    Pandas Analysis                      │

│                  (WoW delta + z-score)                  │

│                          │                              │

│                          ▼                              │

│                   Slack Webhook                         │

│                  (Weekly digest)                        │

└─────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────┐

│                   DASHBOARD (ON-DEMAND)                 │

│                                                         │

│   Browser  ───►  Streamlit App  ───►  Plotly Charts     │

│                 (Streamlit Cloud)   (4 interactive viz) │

└─────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────┐

│                      CI/CD                              │

│                                                         │

│   git push  ───►  GitHub Actions  ───►  flake8 + pytest │

│                                    ───►  terraform plan │

└─────────────────────────────────────────────────────────┘

---

## 🔍 Anomaly Detection — How It Works

Two independent detection methods run in parallel:

**1. Daily Spike Detection (primary)**
- Computes a 14-day rolling mean and standard deviation per service
- Uses `shift(1)` so today's value never influences its own baseline
- Flags any day where cost exceeds mean by 2.5+ standard deviations
- Assigns P1/P2/P3 severity based on z-score magnitude

**2. Weekly Trend Analysis (secondary)**
- Aggregates daily costs into ISO weekly buckets per service
- Computes week-over-week percentage change
- Flags weeks with 35%+ increase as anomalies
- Drops the current incomplete week to eliminate false alerts

Normal range: mean ± 2.5σ

P3 alert:     z-score ≥ 2.0  (mild anomaly)

P2 alert:     z-score ≥ 2.5  (elevated spend)

P1 alert:     z-score ≥ 3.5  (critical spike)

---

## 📊 Dashboard Features

| Feature | Description |
|---|---|
| KPI cards | Total spend, anomaly count, top cost driver, avg daily |
| Spend trend | Area chart — total weekly spend over 90 days |
| Service breakdown | Stacked bar chart — per-service weekly costs |
| Anomaly timeline | Scatter plot — when and which service spiked |
| Cost distribution | Donut chart — % share per service |
| Anomaly cards | Color-coded P1/P2/P3 alert cards |
| Savings panel | Rule-based recommendations per top cost driver |
| Service filter | Sidebar multiselect — filter all charts simultaneously |

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Language | Python 3.11 | Core pipeline logic |
| Data | Boto3 + AWS Cost Explorer API | Cost data ingestion |
| Analysis | Pandas + NumPy | Anomaly detection pipeline |
| Visualization | Plotly + Streamlit | Interactive dashboard |
| Notifications | Slack Incoming Webhooks | Weekly digest alerts |
| Compute | AWS Lambda | Serverless pipeline execution |
| Storage | AWS S3 | Raw + processed cost data |
| Scheduler | AWS EventBridge | Weekly cron trigger |
| Security | AWS IAM | Least-privilege role |
| IaC | Terraform | Infrastructure as code |
| CI/CD | GitHub Actions | Lint + test on every push |
| Hosting | Streamlit Cloud | Free public dashboard |
| Testing | pytest + pytest-cov | 28 tests, 73% coverage |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- AWS CLI configured (`aws configure`)
- Terraform 1.6+
- Git

### 1. Clone and install

```bash
git clone https://github.com/MihirShrivaastav/cloud-cost-intelligence.git
cd cloud-cost-intelligence
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Generate mock data and run analysis

```bash
# Generate 90 days of realistic mock AWS cost data
python ingestion/mock_data.py

# Run anomaly detection pipeline
python analysis/analyzer.py
```

### 3. Launch the dashboard

```bash
streamlit run dashboard/app.py
# Opens at http://localhost:8501
```

### 4. Send a Slack notification

```bash
# Add your webhook URL to .env
echo 'SLACK_WEBHOOK_URL=https://hooks.slack.com/...' > .env

python notifications/slack_notifier.py
```

### 5. Deploy infrastructure (optional)

```bash
cd infra
bash build_lambda.sh

# Add your variables
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values

terraform init
terraform apply -var-file="terraform.tfvars"
```

---

## 📁 Project Structure
cloud-cost-intelligence/

├── ingestion/

│   ├── init.py

│   └── mock_data.py          # Generates 90d realistic AWS cost data

├── analysis/

│   ├── init.py

│   └── analyzer.py           # Dual anomaly detection pipeline

├── notifications/

│   ├── init.py

│   └── slack_notifier.py     # Slack Block Kit formatter + webhook sender

├── dashboard/

│   ├── init.py

│   └── app.py                # Streamlit + Plotly interactive dashboard

├── infra/

│   ├── main.tf               # Lambda, S3, EventBridge, IAM resources

│   ├── variables.tf          # Input variable declarations

│   ├── lambda_handler.py     # AWS Lambda entrypoint

│   └── build_lambda.sh       # Packages Lambda deployment zip

├── tests/

│   └── test_analyzer.py      # 28 pytest tests, 73% coverage

├── .github/

│   └── workflows/

│       └── ci.yml            # Lint → Test → Terraform Plan pipeline

├── .streamlit/

│   └── config.toml           # Dark theme configuration

├── .env                      # Local secrets (gitignored)

├── .gitignore

├── requirements.txt

└── README.md


---

## 🧪 Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage report
pytest tests/ -v --cov=analysis --cov=ingestion --cov-report=term-missing

# Run a specific test class
pytest tests/test_analyzer.py::TestDailySpikeDetection -v
```

**Test coverage breakdown:**

| Module | Tests | Coverage |
|---|---|---|
| `ingestion/mock_data.py` | 10 tests | 100% |
| `analysis/analyzer.py` | 18 tests | 73% |

---

## ☁️ AWS Infrastructure

All resources provisioned via Terraform — one command to create, one to destroy:
aws_s3_bucket                    cloud-cost-intelligence-data-{account_id}

aws_s3_bucket_public_access_block  (all public access blocked)

aws_iam_role                     cloud-cost-intelligence-lambda-role

aws_iam_role_policy              least-privilege: ce:Get* + s3:* (bucket only)

aws_iam_role_policy_attachment   AWSLambdaBasicExecutionRole

aws_lambda_function              cloud-cost-intelligence-analyzer

aws_cloudwatch_event_rule        cron(0 9 ? * MON *)

aws_cloudwatch_event_target      → Lambda

aws_lambda_permission            EventBridge invoke permission

**Estimated monthly cost: $0.00** (all within AWS free tier)

---

## 🔒 Security

- AWS credentials stored as GitHub Secrets — never in code
- Slack webhook URL stored in `.env` — gitignored
- IAM role follows least-privilege principle — only Cost Explorer read + S3 bucket write
- S3 bucket has all public access blocked
- `terraform.tfvars` gitignored — secrets never committed

---

## 🗺️ Roadmap

- [ ] Connect to real AWS Cost Explorer API (swap mock data module)
- [ ] Add multi-account support (AWS Organizations)
- [ ] ML-based anomaly detection (replace z-score with Isolation Forest)
- [ ] Budget threshold alerts (notify when projected spend exceeds budget)
- [ ] Grafana dashboard alternative
- [ ] Terraform remote state (S3 backend + DynamoDB lock)

---

## 👤 Author

**Mihir Srivastava**
[![LinkedIn](https://img.shields.io/badge/LinkedIn-mihirshrivastav-blue?logo=linkedin)](https://linkedin.com/in/mihirshrivastav)
[![GitHub](https://img.shields.io/badge/GitHub-MihirShrivaastav-black?logo=github)](https://github.com/MihirShrivaastav)
[![LeetCode](https://img.shields.io/badge/LeetCode-mihirsrivastav-orange?logo=leetcode)](https://leetcode.com/u/mihirsrivastav)

---

## 📄 License

MIT License — feel free to use this project as a template for your own
cloud cost monitoring system.

---

<p align="center">
  Built with Python · AWS · Terraform · Streamlit · GitHub Actions
</p>
