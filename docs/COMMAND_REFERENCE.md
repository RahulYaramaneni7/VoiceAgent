# Command Reference

Quick reference for common development, testing, and deployment commands.

## Setup & Installation

```bash
# Clone and enter directory
git clone https://github.com/yourusername/voice-agent.git
cd voice-agent

# Create Python virtual environment
python -m venv venv
source venv/bin/activate  # macOS/Linux
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Edit configuration
nano .env  # macOS/Linux
notepad .env  # Windows
```

---

## Database Setup

### Using Docker (Recommended)

```bash
# Start PostgreSQL and Redis
docker-compose up -d postgres redis

# Verify they're running
docker ps

# Stop services
docker-compose down

# View logs
docker-compose logs -f postgres
docker-compose logs -f redis
```

### Manual Setup (macOS with Homebrew)

```bash
# Install services
brew install postgresql@14 redis

# Start services
brew services start postgresql@14
brew services start redis

# Check status
brew services list

# Stop services
brew services stop postgresql@14
brew services stop redis
```

---

## Database Management

```bash
# Create database
psql -U postgres -c "CREATE DATABASE voice_agent_db;"

# Connect to database
psql -U postgres -d voice_agent_db

# Initialize tables
python -c "from scheduler.engine import Base; from config import get_settings; from sqlalchemy import create_engine; engine = create_engine(get_settings().DATABASE_URL); Base.metadata.create_all(engine)"

# Seed sample data
python scripts/seed_db.py

# Reset database (WARNING: Deletes all data)
python -c "from scheduler.engine import Base; from config import get_settings; from sqlalchemy import create_engine; engine = create_engine(get_settings().DATABASE_URL); Base.metadata.drop_all(engine); Base.metadata.create_all(engine)"

# Backup database
pg_dump voice_agent_db > backup.sql

# Restore database
psql voice_agent_db < backup.sql

# Check Redis connection
redis-cli ping
redis-cli info
```

---

## Running Application

### Development Mode (Auto-reload)

```bash
# Start with reload
python -m uvicorn backend.api:app --reload

# Custom host/port
python -m uvicorn backend.api:app --host 0.0.0.0 --port 8001 --reload

# With debug logging
LOG_LEVEL=DEBUG python -m uvicorn backend.api:app --reload
```

### Production Mode

```bash
# Using Gunicorn (4 workers)
gunicorn -w 4 -k uvicorn.workers.UvicornWorker backend.api:app --bind 0.0.0.0:8000

# Using Uvicorn without reload
python -m uvicorn backend.api:app --host 0.0.0.0 --port 8000
```

### Docker

```bash
# Build image
docker build -t voice-agent:latest .

# Run container
docker run -p 8000:8000 --env-file .env voice-agent:latest

# Full stack (with dependencies)
docker-compose up -d

# View logs
docker-compose logs -f voice-agent

# Run specific service
docker-compose up -d voice-agent

# Stop everything
docker-compose down

# Remove volumes (data)
docker-compose down -v
```

---

## Testing

### Unit Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_appointment.py -v

# Run specific test
pytest tests/test_appointment.py::test_book_appointment -v

# With coverage
pytest tests/ --cov=. --cov-report=html

# View coverage report
open htmlcov/index.html

# Fast mode (no coverage)
pytest tests/ -v --no-cov
```

### Integration Tests

```bash
# Run integration tests
pytest tests/integration -v

# With databases (requires Docker)
docker-compose up -d postgres redis
pytest tests/integration -v
```

### Load Testing

```bash
# Locust load test
locust -f tests/load_test.py --host=http://localhost:8000 -u 50 -r 5

# 50 users, spawn rate 5/sec
# Open browser to http://localhost:8089
```

### Manual Testing

```bash
# Health check
curl http://localhost:8000/health

# Metrics
curl http://localhost:8000/metrics

# Get appointments
curl http://localhost:8000/appointments/patient_123

# Check availability
curl http://localhost:8000/availability/doc_cardio_001?days=7

# WebSocket test client
python docs/test_client.py

# WebSocket CLI tool
wscat -c ws://localhost:8000/ws/call
```

---

## Code Quality

### Formatting

```bash
# Format with Black
black .

# Format specific file
black backend/api.py

# Check formatting without changes
black --check .
```

### Linting

```bash
# Flake8 linting
flake8 . --max-line-length=100

# Specific file
flake8 backend/api.py

# Show statistics
flake8 . --statistics
```

### Type Checking

```bash
# MyPy type checking
mypy . --ignore-missing-imports

# Specific file
mypy backend/api.py --ignore-missing-imports

# Generate report
mypy . --ignore-missing-imports --any-exprs-report .mypy_report
```

### Import Sorting

```bash
# isort
isort .

# Check without changes
isort --check-only .
```

### All Quality Checks

```bash
# Black
black . --check

# Flake8
flake8 . --max-line-length=100

# MyPy
mypy . --ignore-missing-imports

# isort
isort --check-only .
```

---

## Monitoring & Debugging

### Logs

```bash
# View application logs
tail -f app.log

# Last N lines
tail -n 50 app.log

# Search logs
grep "ERROR" app.log

# Docker logs
docker-compose logs -f voice-agent
docker-compose logs -f voice-agent --tail 100
```

### Metrics

```bash
# Get performance metrics
curl http://localhost:8000/metrics | jq

# Pretty print JSON
curl http://localhost:8000/metrics | python -m json.tool

# Save metrics
curl http://localhost:8000/metrics > metrics.json
```

### Database Queries

```bash
# Connect to database
psql -U postgres -d voice_agent_db

# List tables
\dt

# Describe table
\d appointments

# Count records
SELECT COUNT(*) FROM appointments;

# View recent appointments
SELECT * FROM appointments ORDER BY created_at DESC LIMIT 10;
```

### Redis

```bash
# Connect to Redis
redis-cli

# Check memory
INFO memory

# List keys
KEYS *

# Check session
GET session:sess_abc123

# Clear all (WARNING)
FLUSHALL
```

---

## Deployment

### Local

```bash
# Full local stack
docker-compose up -d
curl http://localhost:8000/health
```

### AWS

```bash
# Create ECR repository
aws ecr create-repository --repository-name voice-agent

# Login
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

# Build and push
docker build -t voice-agent:latest .
docker tag voice-agent:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/voice-agent:latest
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/voice-agent:latest
```

### Google Cloud

```bash
# Build and push
gcloud builds submit --region=us-central1 --config=gcp/cloudbuild.yaml

# Deploy
gcloud run deploy voice-agent \
  --image gcr.io/<project-id>/voice-agent:latest \
  --region us-central1 \
  --platform managed
```

### Kubernetes

```bash
# Create namespace
kubectl create namespace voice-agent

# Apply manifests
kubectl apply -f k8s/deployment.yaml -n voice-agent

# Check status
kubectl get pods -n voice-agent

# View logs
kubectl logs -f <pod-name> -n voice-agent

# Scale
kubectl scale deployment voice-agent --replicas=3 -n voice-agent

# Delete
kubectl delete namespace voice-agent
```

---

## Environment Variables

```bash
# Show current environment
env | grep VOICE
env | grep OPENAI
env | grep DATABASE

# Set variable (temporary)
export OPENAI_API_KEY=sk-xxxxx

# Set in .env file (persistent)
echo "OPENAI_API_KEY=sk-xxxxx" >> .env

# Load from .env
source .env
```

---

## Git Workflow

```bash
# Clone repository
git clone https://github.com/yourusername/voice-agent.git

# Create feature branch
git checkout -b feature/amazing-feature

# Make changes
# ... edit files ...

# Stage changes
git add .

# Commit
git commit -m "Add amazing feature"

# Push
git push origin feature/amazing-feature

# Create Pull Request
# (on GitHub web interface)

# Merge to main
git checkout main
git merge feature/amazing-feature

# Tag release
git tag -a v1.0.0 -m "Release 1.0.0"
git push origin v1.0.0
```

---

## Troubleshooting

### Check Service Status

```bash
# Check all services
docker-compose ps

# Check PostgreSQL
docker exec voice-agent-postgres pg_isready

# Check Redis
docker exec voice-agent-redis redis-cli ping

# Check API
curl http://localhost:8000/health
```

### Clear Caches

```bash
# Python cache
find . -type d -name __pycache__ -exec rm -r {} +
find . -name "*.pyc" -delete

# Pip cache
pip cache purge

# Docker
docker system prune -a
```

### Reset Environment

```bash
# Remove all containers
docker-compose down -v

# Restart clean
docker-compose up -d

# Check logs
docker-compose logs -f
```

---

## Performance Analysis

```bash
# Generate coverage report
pytest tests/ --cov=. --cov-report=html
open htmlcov/index.html

# Profile application
python -m cProfile -o profile.prof backend/api.py

# View profile
python -m pstats profile.prof

# Memory profiling
pip install memory_profiler
python -m memory_profiler backend/api.py
```

---

## Useful Aliases

Add to `~/.bash_profile` or `~/.zshrc`:

```bash
# Development
alias venv-activate='source venv/bin/activate'
alias dev='python -m uvicorn backend.api:app --reload'
alias test='pytest tests/ -v'
alias lint='black . && flake8 . && mypy .'

# Docker
alias dc='docker-compose'
alias dcup='docker-compose up -d'
alias dcdown='docker-compose down'
alias dclogs='docker-compose logs -f'

# Database
alias psql-connect='psql -U postgres -d voice_agent_db'
alias redis-connect='redis-cli'
```

---

## Useful Links

- **API Docs**: http://localhost:8000/docs
- **OpenAPI Schema**: http://localhost:8000/openapi.json
- **Redoc**: http://localhost:8000/redoc
- **GitHub**: https://github.com/yourusername/voice-agent
- **Docs**: https://docs.voiceagent.ai

---

## Getting Help

```bash
# Check version
python --version
pip --version
docker --version

# Help on commands
python -m uvicorn --help
pytest --help
docker-compose --help

# View logs
docker-compose logs -f

# SSH into container
docker-compose exec voice-agent bash

# Check system info
system_profiler SPHardwareDataType  # macOS
lsb_release -a  # Linux
systeminfo  # Windows
```

---

**Pro Tip**: Save this file and reference frequently during development!

Last Updated: April 20, 2026
