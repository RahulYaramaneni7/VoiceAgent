# Installation & Setup Guide

## Prerequisites

### System Requirements
- **OS**: Linux, macOS, or Windows (with WSL2)
- **RAM**: 4GB minimum, 8GB recommended
- **Disk**: 2GB free space
- **Python**: 3.10+ (verify with `python --version`)
- **Docker**: 20.10+ (for containerized setup)

### Services Required
- **PostgreSQL**: 14+ for appointment data
- **Redis**: 7+ for session management
- **Google Cloud Account** (optional, for STT/TTS)
- **OpenAI API Account** (required for LLM)

---

## Step-by-Step Installation

### 1. Clone Repository

```bash
git clone https://github.com/yourusername/voice-agent.git
cd voice-agent
```

### 2. Set Up Python Environment

#### Option A: Using venv (Recommended)

```bash
# Create virtual environment
python -m venv venv

# Activate it
# On macOS/Linux:
source venv/bin/activate

# On Windows:
venv\Scripts\activate

# Upgrade pip
pip install --upgrade pip setuptools wheel
```

#### Option B: Using Conda

```bash
conda create -n voice-agent python=3.10
conda activate voice-agent
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

**Troubleshooting**:
- If you get PostgreSQL driver errors: `pip install psycopg2-binary --force-reinstall`
- If you get audio library errors: `pip install librosa --no-binary librosa`

### 4. Set Up Environment Variables

```bash
# Copy example
cp .env.example .env

# Edit with your credentials
# For macOS/Linux:
nano .env

# For Windows (using PowerShell):
notepad .env
```

**Required Variables**:
```bash
# OpenAI (REQUIRED)
OPENAI_API_KEY=sk-your-api-key-here

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/voice_agent_db
REDIS_URL=redis://localhost:6379/0

# Optional: Google Cloud (for STT/TTS)
GOOGLE_CLOUD_CREDENTIALS_PATH=/path/to/credentials.json
```

---

## Database Setup

### Option 1: Using Docker (Easiest)

```bash
# Start PostgreSQL and Redis
docker-compose up -d postgres redis

# Verify they're running
docker ps
```

### Option 2: Manual Installation

#### PostgreSQL Installation

**macOS (using Homebrew)**:
```bash
brew install postgresql@14
brew services start postgresql@14
psql postgres
```

**Ubuntu/Debian**:
```bash
sudo apt-get install postgresql postgresql-contrib
sudo service postgresql start
sudo -i -u postgres
```

**Windows**:
Download from https://www.postgresql.org/download/windows/

#### Create Database

```bash
# Connect to PostgreSQL
psql -U postgres

# Create database
CREATE DATABASE voice_agent_db;
CREATE USER voice_agent WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE voice_agent_db TO voice_agent;

# Exit
\q
```

#### Redis Installation

**macOS (using Homebrew)**:
```bash
brew install redis
brew services start redis
```

**Ubuntu/Debian**:
```bash
sudo apt-get install redis-server
sudo service redis-server start
```

**Windows**:
Use Windows Subsystem for Linux (WSL2) or Docker

---

## Initialize Application

### 1. Verify Database Connections

```bash
# Test PostgreSQL
psql -U postgres -d voice_agent_db -c "SELECT 1"

# Test Redis
redis-cli ping
# Should respond: PONG
```

### 2. Run Database Migrations

```bash
python -c "
from scheduler.engine import Base
from config import get_settings
from sqlalchemy import create_engine

settings = get_settings()
engine = create_engine(settings.DATABASE_URL)
Base.metadata.create_all(engine)
print('✓ Database tables created')
"
```

### 3. Seed Sample Data (Optional)

```bash
python scripts/seed_db.py
```

**This creates**:
- 3 sample doctors
- 3 sample patients
- Weekly availability schedules

---

## Start the Application

### Option 1: Development Mode (with Auto-reload)

```bash
python -m uvicorn backend.api:app --reload --host 0.0.0.0 --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### Option 2: Using Docker Compose

```bash
docker-compose up
```

### Option 3: Production Mode (using Gunicorn)

```bash
gunicorn -w 4 -k uvicorn.workers.UvicornWorker backend.api:app --bind 0.0.0.0:8000
```

---

## Verify Installation

### 1. Health Check

```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "timestamp": "2026-04-20T10:30:00Z",
  "version": "1.0.0"
}
```

### 2. API Metrics

```bash
curl http://localhost:8000/metrics
```

### 3. WebSocket Connection

```bash
python docs/test_client.py
```

---

## Configuration Guide

### Latency Tuning

Edit `.env` to adjust latency targets:

```bash
# Target latency for each stage (milliseconds)
STT_LATENCY_TARGET=100
AGENT_LATENCY_TARGET=200
TTS_LATENCY_TARGET=100
END_TO_END_LATENCY_TARGET=450
```

### Memory Configuration

```bash
# Session memory TTL (seconds)
REDIS_TTL=3600

# How long to keep persistent data (days)
PERSISTENT_MEMORY_RETENTION=30
```

### Agent Settings

```bash
# LLM model to use
OPENAI_MODEL=gpt-4-turbo-preview

# Maximum tool calls per reasoning cycle
AGENT_MAX_TOOL_CALLS=10

# Reasoning timeout (seconds)
AGENT_REASONING_TIMEOUT=5
```

### Speech Services

```bash
# STT Service: google or whisper
STT_SERVICE=google

# TTS Service: google or elevenlabs
TTS_SERVICE=google
```

---

## Troubleshooting

### Connection Errors

**PostgreSQL Connection Refused**:
```bash
# Check if PostgreSQL is running
sudo service postgresql status

# Start if not running
sudo service postgresql start

# Verify connection
psql -U postgres -d voice_agent_db -c "SELECT 1"
```

**Redis Connection Refused**:
```bash
# Check if Redis is running
redis-cli ping

# Start if not running
redis-server
```

### Import Errors

**ModuleNotFoundError: No module named 'xxx'**:
```bash
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Or try each package individually
pip install -e .
```

### API Not Responding

**Port Already in Use**:
```bash
# Find process using port 8000
lsof -i :8000  # macOS/Linux
netstat -ano | findstr :8000  # Windows

# Kill process or use different port
python -m uvicorn backend.api:app --port 8001
```

### Google Cloud Credentials

**If using Google STT/TTS**:

1. Create service account on Google Cloud Console
2. Download JSON key file
3. Set environment variable:
```bash
export GOOGLE_CLOUD_CREDENTIALS_PATH=/path/to/credentials.json
```

Or set in `.env`:
```bash
GOOGLE_CLOUD_CREDENTIALS_PATH=/home/user/gcloud-credentials.json
```

### Audio Processing Issues

**If audio library fails**:
```bash
# Install audio dependencies (Ubuntu)
sudo apt-get install libsndfile1 libopenblas0 liblapack3

# Reinstall librosa
pip install --force-reinstall librosa==0.10.0
```

---

## Development Setup

### Code Quality Tools

```bash
# Format code
black . --line-length 100

# Lint
flake8 . --max-line-length=100

# Type check
mypy . --ignore-missing-imports

# All together
make lint
```

### Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test
pytest tests/test_appointment.py -v

# With coverage
pytest tests/ --cov=. --cov-report=html
# Open: htmlcov/index.html
```

### Running Tests in Docker

```bash
# Build test image
docker build -t voice-agent-test -f Dockerfile.test .

# Run tests
docker run voice-agent-test
```

---

## IDE Setup

### VS Code

**Recommended Extensions**:
1. Python (Microsoft)
2. Pylance (Microsoft)
3. REST Client (Huachao Mao)
4. Docker (Microsoft)
5. Redis (cweijan)

**.vscode/settings.json**:
```json
{
  "python.formatting.provider": "black",
  "python.linting.enabled": true,
  "python.linting.flake8Enabled": true,
  "python.linting.flake8Args": ["--max-line-length=100"],
  "[python]": {
    "editor.defaultFormatter": "ms-python.python",
    "editor.formatOnSave": true,
    "editor.codeActionsOnSave": {
      "source.organizeImports": true
    }
  }
}
```

### PyCharm

1. Open project
2. Configure interpreter: File → Settings → Project → Python Interpreter
3. Select venv
4. Enable code inspections: File → Settings → Editor → Inspections

---

## Next Steps

1. **Read the API Documentation**: [API.md](API.md)
2. **Understand Architecture**: [ARCHITECTURE.md](ARCHITECTURE.md)
3. **Deploy to Production**: [DEPLOYMENT.md](DEPLOYMENT.md)
4. **Run Test Client**: `python docs/test_client.py`
5. **Check Logs**: `tail -f /var/log/voice-agent/app.log`

---

## Getting Help

### Common Questions

**Q: How do I change the port?**
```bash
python -m uvicorn backend.api:app --port 8001
```

**Q: How do I enable debug logging?**
```bash
# Set in .env
LOG_LEVEL=DEBUG
```

**Q: How do I reset the database?**
```bash
# WARNING: This deletes all data
python -c "
from scheduler.engine import Base
from config import get_settings
from sqlalchemy import create_engine

settings = get_settings()
engine = create_engine(settings.DATABASE_URL)
Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)
print('✓ Database reset')
"
```

### Support Channels

- **GitHub Issues**: [Report bugs](https://github.com/yourusername/voice-agent/issues)
- **Email**: support@voiceagent.ai
- **Documentation**: https://docs.voiceagent.ai
- **Community**: [Discussion Forum](https://github.com/yourusername/voice-agent/discussions)

---

## Verification Checklist

- [ ] Python 3.10+ installed
- [ ] PostgreSQL running and accessible
- [ ] Redis running and accessible
- [ ] All dependencies installed (`pip list | grep`)
- [ ] `.env` file configured
- [ ] Database tables created
- [ ] Health check endpoint responds
- [ ] Test client connects successfully
- [ ] Sample data seeded (optional)
- [ ] No errors in application logs

If all boxes are checked, your installation is complete! 🎉
