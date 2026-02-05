# Xrecorder - Audio/Video Transcription System

AI-powered audio and video transcription system with speaker diarization, sentiment analysis, and integrations.

## Quick Start

```bash
# 1. Copy environment file and configure
cp .env.example .env
# Edit .env with your API keys

# 2. Start all services
docker-compose up -d

# 3. Access the application
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000/api/docs
```

## Project Structure

```
Xrecorder/
├── backend/                 # FastAPI + Celery backend
│   ├── app/
│   │   ├── api/routes/      # API endpoints
│   │   ├── core/            # Config, security, logging
│   │   ├── models/          # SQLAlchemy models
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── services/        # Business logic
│   │   │   └── llm/         # LLM provider abstraction
│   │   └── workers/         # Celery tasks
│   └── alembic/             # Database migrations
├── frontend/                # Next.js frontend
│   └── src/
│       ├── app/             # Pages (App Router)
│       ├── components/      # React components
│       └── lib/             # API client, auth
├── nginx/                   # Reverse proxy config
└── docker-compose.yml       # Container orchestration
```

## Tech Stack

- **Backend**: Python 3.11, FastAPI, Celery, Redis
- **Frontend**: Next.js 14, React, Tailwind CSS, Chart.js
- **Database**: PostgreSQL
- **Transcription**: Google Speech-to-Text API
- **LLM Providers**: Gemini (default), OpenAI, Anthropic, Ollama

## Development Commands

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# Run migrations
alembic upgrade head

# Celery worker
celery -A app.workers.celery_app worker --loglevel=info

# Frontend
cd frontend
npm install
npm run dev
```

## Required API Keys

| Service | Purpose | Required |
|---------|---------|----------|
| Google Cloud | Speech-to-Text, Drive, OAuth | Yes |
| Gemini | Default LLM | Yes |
| Salesforce | CRM integration | Yes |
| OpenAI | Alternative LLM | No |
| Anthropic | Alternative LLM | No |

## LLM Provider Configuration

The system supports multiple LLM providers via a pluggable architecture:

```python
# Set default provider
LLM_PROVIDER=gemini  # gemini | openai | anthropic | ollama

# For Ollama (local models)
OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_MODEL=llama3
```

## Key Features

1. **Transcription**: Google Speech-to-Text with speaker diarization
2. **AI Analysis**: Sentiment analysis, entity extraction, summaries
3. **Visualizations**: Word cloud, sentiment timeline, engagement metrics
4. **Integrations**: Google Drive import, Salesforce export
5. **Admin Panel**: User management, system health, metrics

## API Endpoints

- `POST /api/upload` - Upload audio/video file
- `GET /api/transcriptions` - List transcriptions
- `GET /api/transcriptions/{id}` - Get transcription details
- `GET /api/analytics/{id}/insights` - Get all insights
- `GET /api/admin/health` - System health check

## Database Models

- **User**: Google SSO authentication
- **Transcription**: Audio/video processing results
- **Integration**: External service connections

## Testing

```bash
# Backend tests
cd backend && pytest

# Frontend tests
cd frontend && npm test
```

## Deployment

For production deployment:

1. Update `docker-compose.yml` for production settings
2. Configure HTTPS in nginx
3. Set secure environment variables
4. Enable CORS for your domain
5. Configure backup strategy for PostgreSQL
