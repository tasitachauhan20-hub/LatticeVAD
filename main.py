
import io
import os
import json
import base64
from typing import Optional
from enum import Enum
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Header
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import numpy as np
import librosa

# Attempt to import TensorFlow; model-related code uses it when available.
try:
    import tensorflow as tf
    from tensorflow.keras.models import load_model
    TF_AVAILABLE = True
except Exception:
    TF_AVAILABLE = False

# Configuration
API_KEY_NAME = "x-api-key"
VALID_API_KEYS = {"sk_test_123456789", "LATTICE_PROD_9921"}
MODEL_PATH = os.path.join(os.path.dirname(__file__), 'models', 'vad_cnn')

app = FastAPI(title="LatticeVAD AI Voice Detection API")

# Add CORS middleware to allow frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (adjust for production)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Classification(str, Enum):
    AI_GENERATED = 'AI_GENERATED'
    HUMAN = 'HUMAN'


class VoiceDetectionRequest(BaseModel):
    language: str
    audioFormat: str
    audioBase64: str


def load_trained_model():
    if TF_AVAILABLE and os.path.isdir(MODEL_PATH):
        try:
            model = load_model(MODEL_PATH)
            print('Loaded model from', MODEL_PATH)
            return model
        except Exception as e:
            print('Failed to load model:', e)
    return None


MODEL = load_trained_model()


def extract_log_mel(audio_bytes: bytes, sr: int = 22050, n_mels: int = 64, max_frames: int = 128):
    """Return log-mel spectrogram padded/truncated to (n_mels, max_frames)."""
    with io.BytesIO(audio_bytes) as fh:
        y, sr = librosa.load(fh, sr=sr, mono=True)

    # Compute mel spectrogram
    mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=n_mels, fmax=8000)
    log_mel = librosa.power_to_db(mel, ref=np.max)

    # Normalize
    log_mel = (log_mel - log_mel.mean()) / (log_mel.std() + 1e-6)

    # Ensure time dimension equals max_frames
    if log_mel.shape[1] < max_frames:
        pad_width = max_frames - log_mel.shape[1]
        log_mel = np.pad(log_mel, ((0, 0), (0, pad_width)), mode='constant')
    else:
        log_mel = log_mel[:, :max_frames]

    return log_mel.astype(np.float32)


def extract_voice_features(audio_bytes: bytes):
    """
    Extract core forensic features. AI detection key indicators:
    - Low temporal variance (AI is synthetic/steady)
    - Low pitch variation (AI is regulated)
    - Uniform spectral distribution (AI synthetic)
    - High spectral regularity (AI consistent)
    """
    with io.BytesIO(audio_bytes) as fh:
        y, sr = librosa.load(fh, sr=22050, mono=True)
    
    if len(y) == 0:
        return None
    
    features = {}
    
    # Core metric 1: Frame-level energy variance (MOST IMPORTANT)
    # AI speech has VERY LOW frame-to-frame energy changes (steady)
    # Human speech has HIGH frame-to-frame energy changes (dynamic)
    frame_length = 2048
    hop_length = 512
    frames = librosa.util.frame(y, frame_length=frame_length, hop_length=hop_length)
    frame_energies = np.sqrt(np.sum(frames**2, axis=0))
    frame_energy_var = np.var(frame_energies)
    frame_energy_delta = np.mean(np.abs(np.diff(frame_energies)))
    features['frame_energy_var'] = frame_energy_var
    features['frame_energy_delta'] = frame_energy_delta
    
    # Core metric 2: Spectral centroid stability (pitch tracking)
    # AI has STEADY pitch, humans have VARYING pitch
    spec_cent = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
    spec_cent_var = np.var(spec_cent)
    spec_cent_delta = np.mean(np.abs(np.diff(spec_cent)))
    features['spec_cent_var'] = spec_cent_var
    features['spec_cent_delta'] = spec_cent_delta
    
    # Core metric 3: MFCC frame variance
    # AI MFCCs are consistent across frames, humans vary
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    mfcc_frame_var = np.mean(np.var(mfcc, axis=1))  # Variance per MFCC coefficient
    mfcc_temporal_var = np.std(np.std(mfcc, axis=0))  # How much coefficients vary over time
    features['mfcc_frame_var'] = mfcc_frame_var
    features['mfcc_temporal_var'] = mfcc_temporal_var
    
    # Core metric 4: Zero crossing rate (voice smoothness)
    # AI voices are smoother (lower ZCR), human voices more complex
    zcr = librosa.feature.zero_crossing_rate(y)[0]
    features['zcr_mean'] = np.mean(zcr)
    features['zcr_std'] = np.std(zcr)
    
    return features


def model_predict_from_bytes(audio_bytes: bytes):
    """Return (classification, confidence, explanation) with INVERTED detection logic."""
    try:
        features = extract_log_mel(audio_bytes)
    except Exception as e:
        return Classification.HUMAN, 0.5, 'Unable to extract features'

    if MODEL is None:
        try:
            voice_features = extract_voice_features(audio_bytes)
            if voice_features is None:
                return Classification.HUMAN, 0.5, 'Audio too short'
            
            # Extract measurements
            frame_energy_delta = voice_features.get('frame_energy_delta', 0.0)
            mfcc_temporal_var = voice_features.get('mfcc_temporal_var', 0.0)
            spec_cent_delta = voice_features.get('spec_cent_delta', 0.0)
            zcr_mean = voice_features.get('zcr_mean', 0.0)
            frame_energy_var = voice_features.get('frame_energy_var', 0.0)
            spec_cent_var = voice_features.get('spec_cent_var', 0.0)
            
            # AI indicator counter - INVERTED LOGIC
            # AI = Many low variance indicators
            ai_score = 0.0
            human_reasons = []
            ai_reasons = []
            
            # Core indicator 1: Frame energy stability (MOST IMPORTANT)
            # AI: frame_energy_delta should be VERY LOW (synthetic steady)
            # Human: frame_energy_delta should be HIGH (natural dynamics)
            if frame_energy_delta < 0.0005:
                ai_score += 2.0  # Strong AI indicator
                ai_reasons.append("extremely stable amplitude")
            elif frame_energy_delta < 0.001:
                ai_score += 1.0
                ai_reasons.append("steady amplitude")
            elif frame_energy_delta > 0.008:
                ai_score -= 1.5  # Strong human indicator
                human_reasons.append("dynamic amplitude")
            elif frame_energy_delta > 0.004:
                ai_score -= 0.5
                human_reasons.append("varies amplitude")
            
            # Core indicator 2: MFCC temporal consistency (CRITICAL)
            # AI: mfcc_temporal_var should be VERY LOW (consistent)
            # Human: mfcc_temporal_var should be HIGH (changing)
            if mfcc_temporal_var < 0.08:
                ai_score += 2.0  # Strong AI indicator
                ai_reasons.append("consistent spectral pattern")
            elif mfcc_temporal_var < 0.15:
                ai_score += 0.5
                ai_reasons.append("stable spectral")
            elif mfcc_temporal_var > 0.8:
                ai_score -= 1.5  # Strong human indicator
                human_reasons.append("natural spectral variation")
            elif mfcc_temporal_var > 0.3:
                ai_score -= 0.5
                human_reasons.append("varying spectral")
            
            # Core indicator 3: Pitch delta (spec_cent_delta)
            # AI: should be VERY LOW (regulated pitch)
            # Human: should be HIGH (natural pitch variation)
            if spec_cent_delta < 3.0:
                ai_score += 1.5
                ai_reasons.append("regulated pitch")
            elif spec_cent_delta < 10.0:
                ai_score += 0.5
                ai_reasons.append("steady pitch")
            elif spec_cent_delta > 150.0:
                ai_score -= 1.5  # Strong human indicator
                human_reasons.append("natural pitch variation")
            elif spec_cent_delta > 50.0:
                ai_score -= 0.5
                human_reasons.append("pitch changes")
            
            # Core indicator 4: ZCR smoothness
            # AI: should be LOW (smooth synthetic waveform)
            # Human: should be HIGH ( complex natural waveform)
            if zcr_mean < 0.03:
                ai_score += 0.5
                ai_reasons.append("smooth waveform")
            elif zcr_mean > 0.15:
                ai_score -= 0.5
                human_reasons.append("complex waveform")
            
            # CLASSIFICATION - INVERTED VOTING LOGIC
            if ai_score >= 2.5:
                # Clear AI detection
                classification = Classification.AI_GENERATED
                confidence = round(min(0.85 + (ai_score - 2.5) * 0.05, 0.98), 3)
                reason_text = " + ".join(ai_reasons[:3]) if ai_reasons else "synthetic characteristics"
                explanation = f'AI-GENERATED: {reason_text} (confidence: {confidence})'
            elif ai_score <= -1.5:
                # Clear human detection
                classification = Classification.HUMAN
                confidence = round(min(0.80 + abs(ai_score + 1.5) * 0.05, 0.98), 3)
                reason_text = " + ".join(human_reasons[:3]) if human_reasons else "natural characteristics"
                explanation = f'HUMAN: {reason_text} (confidence: {confidence})'
            elif ai_score > 0:
                # Likely AI
                classification = Classification.AI_GENERATED
                confidence = round(min(0.55 + ai_score * 0.1, 0.75), 3)
                reason_text = " + ".join(ai_reasons[:2]) if ai_reasons else "synthetic patterns"
                explanation = f'AI-GENERATED (likely): {reason_text} (confidence: {confidence})'
            else:
                # Likely human
                classification = Classification.HUMAN
                confidence = round(min(0.55 + abs(ai_score) * 0.1, 0.75), 3)
                reason_text = " + ".join(human_reasons[:2]) if human_reasons else "natural patterns"
                explanation = f'HUMAN (likely): {reason_text} (confidence: {confidence})'
            
            return classification, confidence, explanation
            
        except Exception as e:
            return Classification.HUMAN, 0.5, f'Analysis error: {str(e)}'

    # Use trained model if available
    x = np.expand_dims(features, axis=(0, -1))
    preds = MODEL.predict(x)
    prob = float(preds[0, 0]) if preds.shape[-1] == 1 else float(preds[0].max())

    if preds.shape[-1] == 1:
        ai_prob = prob
    else:
        ai_prob = float(preds[0][1])

    classification = Classification.AI_GENERATED if ai_prob >= 0.5 else Classification.HUMAN
    confidence = round(max(ai_prob, 1-ai_prob), 3)
    explanation = f'Model prediction: {classification} (confidence: {confidence})'
    return classification, confidence, explanation


@app.post('/predict')
async def predict(file: UploadFile = File(...), x_api_key: Optional[str] = Form(None)):
    # API key validation (if provided)
    if x_api_key and x_api_key not in VALID_API_KEYS:
        raise HTTPException(status_code=401, detail='Invalid API key')

    content = await file.read()
    if not content:
        return JSONResponse(status_code=400, content={'status': 'error', 'message': 'Empty file uploaded'})

    try:
        classification, confidence, explanation = model_predict_from_bytes(content)
        return {
            'status': 'success',
            'classification': classification,
            'confidenceScore': float(confidence),
            'explanation': explanation
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={'status': 'error', 'message': str(e)})


@app.get('/health')
async def health():
    return {'status': 'ok', 'model_loaded': MODEL is not None, 'tf_available': TF_AVAILABLE}


@app.get('/api/voice-detection')
async def voice_detection_get():
    """GET endpoint - redirects to show usage"""
    return JSONResponse(
        status_code=405,
        content={
            'status': 'error',
            'message': 'Use POST method with JSON body containing: language, audioFormat (mp3), audioBase64',
            'example': {
                'language': 'en',
                'audioFormat': 'mp3',
                'audioBase64': '<base64-encoded-mp3-file>'
            }
        }
    )


@app.post('/api/voice-detection')
async def voice_detection_api(request: VoiceDetectionRequest, x_api_key: Optional[str] = Header(None)):
    """
    API endpoint for AI voice detection.
    Accepts JSON payload with language, audioFormat, and audioBase64.
    """
    # API key validation
    if x_api_key and x_api_key not in VALID_API_KEYS:
        return JSONResponse(status_code=401, content={'status': 'error', 'message': 'Invalid API key'})

    # Validate audio format
    if request.audioFormat.lower() != 'mp3':
        return JSONResponse(
            status_code=400,
            content={'status': 'error', 'message': 'audioFormat must be mp3'}
        )

    try:
        # Decode base64 to audio bytes
        audio_bytes = base64.b64decode(request.audioBase64)
        classification, confidence, explanation = model_predict_from_bytes(audio_bytes)

        return {
            'status': 'success',
            'language': request.language,
            'classification': classification,
            'confidenceScore': float(confidence),
            'explanation': explanation
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={'status': 'error', 'message': f'Processing failed: {str(e)}'}
        )


# Mount static frontend AFTER all API routes to ensure routes are not intercepted
static_dir = os.path.join(os.path.dirname(__file__), 'simple_frontend')
if os.path.isdir(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")