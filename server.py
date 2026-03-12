#!/usr/bin/env python3
"""
epub2tts_qwen_server

A REST API server for Qwen3-TTS text-to-speech synthesis.
Designed to run on a GPU server and be called by epub2tts or other clients.

Usage:
    python server.py [--host HOST] [--port PORT] [--model MODEL]

    # With gunicorn (production):
    gunicorn -w 1 -b 0.0.0.0:8000 --timeout 300 'server:create_app()'

Example:
    python server.py --host 0.0.0.0 --port 8000
"""

import argparse
import io
import logging
import os
from typing import Optional

import numpy as np
import soundfile as sf
from flask import Flask, Response, jsonify, request

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Global model instance
model = None
model_name = None

# Default model (can be overridden via environment variable)
DEFAULT_MODEL = os.environ.get('QWEN3_TTS_MODEL', 'Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice')


def load_model(name: str = None):
    """Load the Qwen3-TTS model."""
    global model, model_name

    if name is None:
        name = DEFAULT_MODEL

    if model is not None and model_name == name:
        logger.info("Model already loaded")
        return

    logger.info(f"Loading Qwen3-TTS model: {name}")
    from qwen_tts import Qwen3TTSModel
    model = Qwen3TTSModel.from_pretrained(name)
    model_name = name
    logger.info("Model loaded successfully")


def create_app(model_to_load: str = None):
    """Factory function for creating the Flask app (used by gunicorn)."""
    load_model(model_to_load)
    return app


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "healthy",
        "model": model_name,
        "model_loaded": model is not None
    })


@app.route('/v1/tts', methods=['POST'])
def synthesize():
    """
    Text-to-speech synthesis endpoint.

    Request JSON:
    {
        "text": "Text to synthesize",
        "language": "English",  # Optional, default: English
        "speaker": "Chelsie",   # Optional, default: Chelsie
        "instruct": "calm tone" # Optional, voice style instruction
    }

    Response:
        Audio WAV file (audio/wav content-type)
    """
    if model is None:
        return jsonify({"error": "Model not loaded"}), 503

    try:
        data = request.get_json()

        if not data:
            return jsonify({"error": "No JSON data provided"}), 400

        text = data.get('text', '')
        if not text:
            return jsonify({"error": "No text provided"}), 400

        language = data.get('language', 'English')
        speaker = data.get('speaker', 'Chelsie')
        instruct = data.get('instruct', None)

        logger.info(f"Generating TTS: speaker={speaker}, language={language}, text={text[:50]}...")

        # Generate audio
        wavs, sr = model.generate_custom_voice(
            text=text,
            language=language,
            speaker=speaker,
            instruct=instruct
        )

        # Process audio output
        audio = wavs[0] if isinstance(wavs, list) else wavs

        # Convert to numpy if tensor
        if hasattr(audio, 'cpu'):
            audio = audio.cpu().numpy()

        # Ensure correct shape
        if len(audio.shape) > 1:
            audio = audio.squeeze()

        # Convert to WAV bytes
        buffer = io.BytesIO()
        sf.write(buffer, audio, sr, format='WAV')
        buffer.seek(0)

        logger.info(f"Generated {len(audio)} samples at {sr}Hz")

        return Response(
            buffer.read(),
            mimetype='audio/wav',
            headers={
                'Content-Disposition': 'attachment; filename="speech.wav"'
            }
        )

    except Exception as e:
        logger.error(f"Error generating TTS: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/v1/speakers', methods=['GET'])
def list_speakers():
    """List available speakers."""
    # These are the default speakers for CustomVoice model
    speakers = [
        {"name": "Chelsie", "language": "English", "gender": "female"},
        {"name": "Vivian", "language": "English", "gender": "female"},
        {"name": "Ryan", "language": "English", "gender": "male"},
        {"name": "Ethan", "language": "English", "gender": "male"},
        {"name": "Sohee", "language": "Korean", "gender": "female"},
    ]
    return jsonify({"speakers": speakers})


@app.route('/v1/languages', methods=['GET'])
def list_languages():
    """List supported languages."""
    languages = [
        {"code": "en", "name": "English"},
        {"code": "zh", "name": "Chinese"},
        {"code": "ja", "name": "Japanese"},
        {"code": "ko", "name": "Korean"},
    ]
    return jsonify({"languages": languages})


def main():
    parser = argparse.ArgumentParser(description='epub2tts_qwen_server')
    parser.add_argument('--host', type=str, default='0.0.0.0',
                        help='Host to bind to (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=8000,
                        help='Port to bind to (default: 8000)')
    parser.add_argument('--model', type=str,
                        default='Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice',
                        help='Model to load (default: Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice)')
    parser.add_argument('--debug', action='store_true',
                        help='Enable debug mode')

    args = parser.parse_args()

    # Load model before starting server
    load_model(args.model)

    logger.info(f"Starting server on {args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == '__main__':
    main()
