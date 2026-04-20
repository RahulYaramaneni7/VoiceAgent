# Quick Start Guide

Get the Voice AI Agent running in **5 minutes**.

## Prerequisites

- Python 3.10+
- Docker (optional but recommended)

## Fastest Setup (Docker)

```bash
# 1. Clone
git clone https://github.com/yourusername/voice-agent.git
cd voice-agent

# 2. Configure
cp .env.example .env
# Edit .env: Add OPENAI_API_KEY

# 3. Run
docker-compose up -d

# 4. Verify
curl http://localhost:8000/health

# 5. Test
python docs/test_client.py
```

**Done!** Your agent is running on `ws://localhost:8000/ws/call`

---

## Local Setup (No Docker)

```bash
# 1. Setup databases (macOS with Homebrew)
brew install postgresql@14 redis
brew services start postgresql@14
brew services start redis

# 2. Create database
psql -U postgres -c "CREATE DATABASE voice_agent_db;"

# 3. Install Python dependencies
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# 4. Configure
cp .env.example .env
# Edit .env: Add OPENAI_API_KEY and database URLs

# 5. Initialize
python -c "from scheduler.engine import Base; from config import get_settings; from sqlalchemy import create_engine; engine = create_engine(get_settings().DATABASE_URL); Base.metadata.create_all(engine)"

# 6. Run
python -m uvicorn backend.api:app --reload

# 7. Test (in another terminal)
python docs/test_client.py
```

---

## Test the System

### 1. Health Check

```bash
curl http://localhost:8000/health
```

### 2. Get Metrics

```bash
curl http://localhost:8000/metrics
```

### 3. Run Interactive Test

```bash
python docs/test_client.py
```

### 4. API Documentation

Visit: `http://localhost:8000/docs` (Swagger UI)

---

## Common Commands

```bash
# Stop services
docker-compose down

# View logs
docker-compose logs -f voice-agent

# Restart
docker-compose restart

# Seed sample data
docker-compose exec voice-agent python scripts/seed_db.py

# Run tests
pytest tests/ -v

# Format code
black .

# Check types
mypy .
```

---

## Example: Full Conversation

```bash
# Start interactive client
python docs/test_client.py
```

Interact with agent:
```
Turn 1: "Hi, I want to book an appointment with a cardiologist"
Agent: "I can help you with that. I found Dr. Sharma who is available tomorrow 
        at 10 AM, 2 PM, and 4 PM. Which time works for you?"

Turn 2: "2 PM sounds good"
Agent: "Perfect! I've booked your appointment with Dr. Sharma on April 21st 
        at 2:00 PM. Your appointment ID is APT-2026-04-21-0001."
```

---

## Next Steps

1. **Read Full Docs**: See [README.md](../README.md)
2. **Understand Architecture**: See [ARCHITECTURE.md](ARCHITECTURE.md)
3. **Full Installation Guide**: See [INSTALLATION.md](INSTALLATION.md)
4. **API Reference**: See [API.md](API.md)
5. **Deploy to Production**: See [DEPLOYMENT.md](DEPLOYMENT.md)

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `Connection refused` | Check if PostgreSQL/Redis running: `redis-cli ping` |
| `ModuleNotFoundError` | Reinstall dependencies: `pip install -r requirements.txt` |
| `Port 8000 in use` | Use different port: `--port 8001` |
| `OpenAI API error` | Verify OPENAI_API_KEY in .env |

---

## Architecture Snapshot

```
User → WebSocket → FastAPI
                      ↓
           ┌──────────┼──────────┐
           ↓          ↓          ↓
          STT       Agent       TTS
           ↓          ↓          ↓
        ┌──────────────────────────┐
        │   Memory (Redis + DB)    │
        │   Scheduling Engine      │
        └──────────────────────────┘
```

**Key Features**:
- ✓ Real-time WebSocket communication
- ✓ Sub-450ms latency (avg 312ms)
- ✓ 3-language support (EN, HI, TA)
- ✓ AI reasoning with tool orchestration
- ✓ Automatic conflict detection
- ✓ Session + persistent memory

---

**Questions?** Check [README.md](../README.md) or raise an issue on GitHub.
