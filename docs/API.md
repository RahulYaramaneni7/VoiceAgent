# API Documentation

## Base URL

```
http://localhost:8000
ws://localhost:8000
```

## Authentication

Include API key in request header:
```
Authorization: Bearer <api-key>
```

## Response Format

All responses are JSON:

### Success Response
```json
{
  "status": "success",
  "data": { ... },
  "timestamp": "2026-04-20T10:30:00Z"
}
```

### Error Response
```json
{
  "status": "error",
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Detailed error message"
  },
  "timestamp": "2026-04-20T10:30:00Z"
}
```

## Endpoints

### Health Check

Check server status.

```http
GET /health
```

**Response**:
```json
{
  "status": "healthy",
  "timestamp": "2026-04-20T10:30:00Z",
  "version": "1.0.0"
}
```

**Status Codes**:
- `200` - Server is healthy
- `503` - Server is unhealthy (dependencies down)

---

### Metrics

Get system performance metrics.

```http
GET /metrics
```

**Response**:
```json
{
  "aggregates": {
    "total_calls": 42,
    "avg_total_latency_ms": 312.5,
    "min_total_latency_ms": 198.3,
    "max_total_latency_ms": 449.2,
    "target_achievement_rate": 97.6,
    "avg_stt_latency_ms": 85.2,
    "avg_agent_latency_ms": 156.7,
    "avg_tts_latency_ms": 78.4
  },
  "timestamp": "2026-04-20T10:30:00Z"
}
```

**Status Codes**:
- `200` - Metrics retrieved successfully

---

### Get Patient Appointments

Retrieve all appointments for a patient.

```http
GET /appointments/{patient_id}
```

**Path Parameters**:
- `patient_id` (string, required) - Patient identifier

**Query Parameters**:
- `status` (string, optional) - Filter by status: `pending`, `confirmed`, `cancelled`, `completed`

**Response**:
```json
{
  "patient_id": "patient_123",
  "appointments": [
    {
      "id": "apt_001",
      "doctor_id": "doc_cardio_001",
      "hospital_id": "hosp_apollo",
      "date": "2026-05-15T14:30:00Z",
      "status": "confirmed",
      "duration_minutes": 30,
      "notes": "Routine checkup"
    }
  ]
}
```

**Status Codes**:
- `200` - Appointments retrieved
- `404` - Patient not found
- `500` - Server error

---

### Check Doctor Availability

Get available appointment slots for a doctor.

```http
GET /availability/{doctor_id}?days=7
```

**Path Parameters**:
- `doctor_id` (string, required) - Doctor identifier

**Query Parameters**:
- `days` (integer, optional, default=7) - Number of days to check ahead

**Response**:
```json
{
  "doctor_id": "doc_cardio_001",
  "available_slots": [
    {
      "start": "2026-04-22T10:00:00Z",
      "end": "2026-04-22T10:30:00Z"
    },
    {
      "start": "2026-04-22T14:00:00Z",
      "end": "2026-04-22T14:30:00Z"
    }
  ]
}
```

**Status Codes**:
- `200` - Slots retrieved
- `404` - Doctor not found
- `500` - Server error

---

## WebSocket API

### Connection

Connect to WebSocket endpoint:

```
ws://localhost:8000/ws/call
```

### Message Format

All WebSocket messages are JSON.

### Lifecycle

#### 1. Initialize Connection

**Client → Server**:
```json
{
  "type": "init",
  "patient_id": "patient_123",
  "call_type": "inbound"
}
```

**Server → Client**:
```json
{
  "type": "session_init",
  "session_id": "sess_abc123def456",
  "language": "english"
}
```

---

#### 2. Send Audio

**Client → Server**:
```json
{
  "type": "audio",
  "audio": [<binary audio bytes>],
  "language_hint": "english"
}
```

**Parameters**:
- `audio` (array of bytes) - Raw WAV audio, 16-bit, 16kHz sample rate
- `language_hint` (string, optional) - Hint for language detection

---

#### 3. Send Text

Alternative to audio input.

**Client → Server**:
```json
{
  "type": "text",
  "text": "Book appointment with cardiologist tomorrow",
  "language": "english"
}
```

**Parameters**:
- `text` (string) - User input text
- `language` (string) - Language code: `english`, `hindi`, `tamil`

---

#### 4. Receive Response

**Server → Client**:
```json
{
  "type": "response",
  "text": "I found available slots for Dr. Sharma tomorrow at 2 PM and 4 PM. Which time works for you?",
  "audio": [<binary audio bytes>],
  "language": "english",
  "intent": "check_availability",
  "confidence": 0.95,
  "thoughts": [
    {
      "thinking": "User wants to book a cardiologist appointment",
      "observation": "Found 3 available slots"
    }
  ],
  "tool_calls": [
    {
      "tool": "check_availability",
      "parameters": {
        "doctor_id": "doc_cardio_001",
        "date_range_days": 7
      }
    }
  ],
  "latency_ms": 287
}
```

**Fields**:
- `text` (string) - Agent response text
- `audio` (array of bytes) - Synthesized speech audio
- `language` (string) - Response language
- `intent` (string) - Detected user intent
- `confidence` (float) - Confidence score 0-1
- `thoughts` (array) - Agent reasoning trace
- `tool_calls` (array) - Tools executed
- `latency_ms` (integer) - Response time in milliseconds

---

#### 5. Error Response

**Server → Client**:
```json
{
  "type": "error",
  "message": "Failed to process audio",
  "error_code": "STT_TIMEOUT"
}
```

---

### Intent Types

Possible values for `intent` field:

| Intent | Description |
|--------|-------------|
| `book_appointment` | User wants to book appointment |
| `reschedule_appointment` | User wants to change appointment time |
| `cancel_appointment` | User wants to cancel appointment |
| `check_availability` | User wants to see available slots |
| `get_appointment_status` | User wants to check appointment details |
| `none` | No specific intent detected |

---

### Tool Types

Possible values for `tool_calls[].tool` field:

| Tool | Description |
|------|-------------|
| `book_appointment` | Books a new appointment |
| `reschedule_appointment` | Reschedules existing appointment |
| `cancel_appointment` | Cancels an appointment |
| `check_availability` | Gets available slots |
| `get_patient_appointments` | Lists patient's appointments |
| `suggest_alternatives` | Suggests alternative time slots |

---

### Example Conversation

**User connects**:
```json
{"type": "init", "patient_id": "patient_123", "call_type": "inbound"}
```

**Server response**:
```json
{"type": "session_init", "session_id": "sess_abc", "language": "english"}
```

**User input**:
```json
{"type": "text", "text": "Book appointment with cardiologist tomorrow", "language": "english"}
```

**Server response**:
```json
{
  "type": "response",
  "text": "I'll help you book an appointment with our cardiologist. We have slots available tomorrow at 10:00 AM, 2:00 PM, and 4:00 PM. Which time works best for you?",
  "language": "english",
  "intent": "book_appointment",
  "latency_ms": 312,
  ...
}
```

**User input**:
```json
{"type": "text", "text": "2 PM please", "language": "english"}
```

**Server response**:
```json
{
  "type": "response",
  "text": "Perfect! I've booked your appointment with Dr. Sharma on April 21st at 2:00 PM. Your appointment ID is APT-2026-04-21-0001. You'll receive a confirmation SMS shortly.",
  "language": "english",
  "intent": "book_appointment",
  "latency_ms": 298,
  ...
}
```

---

## Rate Limiting

API rate limits:

| Endpoint | Limit |
|----------|-------|
| `/health` | Unlimited |
| `/metrics` | 60 req/min |
| `/appointments/*` | 100 req/min |
| `/availability/*` | 100 req/min |
| WebSocket | 1 active per patient |

Exceeded limits return `429 Too Many Requests`.

---

## Error Codes

| Code | Status | Description |
|------|--------|-------------|
| `INVALID_REQUEST` | 400 | Request validation failed |
| `UNAUTHORIZED` | 401 | API key missing or invalid |
| `NOT_FOUND` | 404 | Resource not found |
| `CONFLICT` | 409 | Resource conflict (e.g., double booking) |
| `RATE_LIMIT` | 429 | Too many requests |
| `SERVER_ERROR` | 500 | Server error |
| `STT_TIMEOUT` | 500 | Speech-to-text timeout |
| `TTS_TIMEOUT` | 500 | Text-to-speech timeout |
| `AGENT_TIMEOUT` | 500 | Agent reasoning timeout |
| `DB_ERROR` | 500 | Database error |

---

## Pagination

List endpoints support pagination:

```
GET /appointments/patient_123?page=1&limit=20
```

**Response**:
```json
{
  "data": [...],
  "pagination": {
    "page": 1,
    "limit": 20,
    "total": 42,
    "pages": 3
  }
}
```

---

## Filtering & Sorting

Supported on list endpoints:

```
GET /appointments/patient_123?status=confirmed&sort=date_desc
```

---

## Client Libraries

### Python

```python
import websockets
import json

async def call_voice_agent():
    async with websockets.connect("ws://localhost:8000/ws/call") as ws:
        # Initialize
        await ws.send(json.dumps({
            "type": "init",
            "patient_id": "patient_123"
        }))
        
        response = await ws.recv()
        print(json.loads(response))
```

### JavaScript

```javascript
const ws = new WebSocket("ws://localhost:8000/ws/call");

ws.onopen = () => {
    ws.send(JSON.stringify({
        type: "init",
        patient_id: "patient_123"
    }));
};

ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    console.log(message);
};
```

---

## API Testing

### cURL

```bash
# Health check
curl http://localhost:8000/health

# Get metrics
curl http://localhost:8000/metrics

# Get patient appointments
curl http://localhost:8000/appointments/patient_123

# Check availability
curl http://localhost:8000/availability/doc_cardio_001?days=7
```

### Postman

Import OpenAPI spec:
```
http://localhost:8000/openapi.json
```

---

## Deprecation Policy

Deprecated APIs are marked with `X-Deprecated-Since` header. Deprecation notice period is 6 months.

---

## Versioning

Current API version: `1.0.0`

Future versions will be available at:
```
/v2/appointments
/v2/availability
etc.
```

All existing endpoints remain available for backward compatibility.

---

## Support

For issues or questions:
- Email: api-support@voiceagent.ai
- Documentation: https://docs.voiceagent.ai
- GitHub: https://github.com/yourusername/voice-agent
