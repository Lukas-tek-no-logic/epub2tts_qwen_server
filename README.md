# epub2tts_qwen_server

A REST API server for Qwen3-TTS text-to-speech synthesis. Designed to run on a GPU server and provide TTS services to epub2tts.

## Requirements

- Python 3.12+
- CUDA-capable GPU with 8GB+ VRAM (recommended)
- ~10GB disk space for model weights

## Installation

```bash
# Clone or copy this directory to your GPU server
cd epub2tts_qwen_server

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Optional: Install FlashAttention for better performance
pip install flash-attn --no-build-isolation
```

## Usage

### Start the Server

```bash
# Default: listen on all interfaces, port 8000
python server.py

# Custom host and port
python server.py --host 0.0.0.0 --port 8080

# Use a different model
python server.py --model Qwen/Qwen3-TTS-12Hz-1.7B-Base

# Debug mode
python server.py --debug
```

### Test the Server

```bash
# Health check
curl http://localhost:8000/health

# List speakers
curl http://localhost:8000/v1/speakers

# Generate speech
curl -X POST http://localhost:8000/v1/tts \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello, this is a test.", "speaker": "Chelsie"}' \
  --output test.wav

# With voice style instruction
curl -X POST http://localhost:8000/v1/tts \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello!", "speaker": "Ryan", "instruct": "excited and energetic"}' \
  --output excited.wav
```

## API Endpoints

### POST /v1/tts

Generate speech from text.

**Request:**
```json
{
    "text": "Text to synthesize",
    "language": "English",
    "speaker": "Chelsie",
    "instruct": "calm and soothing tone"
}
```

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| text | string | Yes | - | Text to synthesize |
| language | string | No | English | Language (English, Chinese, Japanese, Korean) |
| speaker | string | No | Chelsie | Speaker voice name |
| instruct | string | No | null | Voice style instruction |

**Response:**
- Content-Type: `audio/wav`
- Body: WAV audio file

### GET /v1/speakers

List available speakers.

**Response:**
```json
{
    "speakers": [
        {"name": "Chelsie", "language": "English", "gender": "female"},
        {"name": "Ryan", "language": "English", "gender": "male"},
        ...
    ]
}
```

### GET /v1/languages

List supported languages.

**Response:**
```json
{
    "languages": [
        {"code": "en", "name": "English"},
        {"code": "zh", "name": "Chinese"},
        ...
    ]
}
```

### GET /health

Health check endpoint.

**Response:**
```json
{
    "status": "healthy",
    "model": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
    "model_loaded": true
}
```

## Available Models

| Model | Description |
|-------|-------------|
| `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` | Pre-configured speakers with instruction support (default) |
| `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | Voice cloning from reference audio |
| `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` | Create voices from text descriptions |

## Available Speakers (CustomVoice model)

| Speaker | Language | Gender |
|---------|----------|--------|
| Chelsie | English | Female |
| Vivian | English | Female |
| Ryan | English | Male |
| Ethan | English | Male |
| Sohee | Korean | Female |

Check the [Qwen3-TTS documentation](https://github.com/QwenLM/Qwen3-TTS) for additional speakers.

## Running with epub2tts

Once the server is running, use it with epub2tts:

```bash
# On the client machine
epub2tts mybook.epub --engine qwen3 --qwen3-endpoint http://GPU_SERVER_IP:8000/v1/tts

# With custom speaker and instructions
epub2tts mybook.epub --engine qwen3 \
    --qwen3-endpoint http://GPU_SERVER_IP:8000/v1/tts \
    --speaker Ryan \
    --qwen3-instruct "calm narration"
```

## Running as a Service (systemd)

Create `/etc/systemd/system/epub2tts-qwen.service`:

```ini
[Unit]
Description=epub2tts_qwen_server
After=network.target

[Service]
Type=simple
User=your_user
WorkingDirectory=/path/to/epub2tts_qwen_server
Environment="PATH=/path/to/epub2tts_qwen_server/venv/bin"
# For development:
# ExecStart=/path/to/epub2tts_qwen_server/venv/bin/python server.py --host 0.0.0.0 --port 8000
# For production (recommended):
ExecStart=/path/to/epub2tts_qwen_server/venv/bin/gunicorn -w 1 -b 0.0.0.0:8000 --timeout 300 'server:create_app()'
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable epub2tts-qwen
sudo systemctl start epub2tts-qwen
sudo systemctl status epub2tts-qwen
```

## Running with Docker

A `Dockerfile` and `docker-compose.yml` are provided for easy deployment.

### Using Docker Compose (Recommended)

```bash
# Start the server
docker-compose up -d

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

### Using Docker Directly

```bash
# Build the image
docker build -t epub2tts_qwen_server .

# Run with GPU support
docker run -d --gpus all -p 8000:8000 \
    -v huggingface-cache:/root/.cache/huggingface \
    --name epub2tts-qwen epub2tts_qwen_server

# View logs
docker logs -f epub2tts-qwen

# Stop
docker stop epub2tts-qwen && docker rm epub2tts-qwen
```

## Production Deployment

For production use, consider using gunicorn instead of Flask's built-in server:

```bash
# Run with gunicorn (1 worker, 5 minute timeout for long texts)
gunicorn -w 1 -b 0.0.0.0:8000 --timeout 300 'server:create_app()'

# With custom model via environment variable
QWEN3_TTS_MODEL=Qwen/Qwen3-TTS-12Hz-1.7B-Base gunicorn -w 1 -b 0.0.0.0:8000 --timeout 300 'server:create_app()'
```

**Note:** Use only 1 worker (`-w 1`) since the model is loaded globally. Multiple workers would each load a copy of the model, consuming excessive GPU memory.

## Troubleshooting

### Out of Memory

- Use FlashAttention: `pip install flash-attn --no-build-isolation`
- Reduce batch size or use a smaller model
- Check GPU memory with `nvidia-smi`

### Model Download Issues

- Ensure internet access
- Check HuggingFace credentials for gated models
- Set `HF_HOME` environment variable for custom cache location

### Audio Quality Issues

- Try different speakers
- Use voice instructions to adjust style
- Ensure input text is clean and properly formatted
