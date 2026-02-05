# LatticeVAD — AI Voice Detection Prototype

This repository contains a full-stack prototype for detecting AI-generated vs human voice.

Overview
- Backend: FastAPI server in `main.py` with `/predict` file upload endpoint and model inference.
- Model: Small CNN trained on log-mel spectrograms. Training code in `train.py` and model definition in `model.py`.
- Frontend: A minimal static UI in `simple_frontend/` that uploads audio and shows results.

Important: For reproducible results and package compatibility use Python 3.11 (or 3.10). Newer Python versions (3.13) may not have prebuilt wheels for TensorFlow and numpy.

Project Structure
- App files
  - `main.py` — FastAPI app, prediction endpoint, feature extraction and model loading
  - `train.py` — Training script to create `models/vad_cnn`
  - `model.py` — Keras model definition
  - `requirements.txt` — Python dependencies
  - `simple_frontend/` — Minimal HTML/CSS/JS demo
  - `dataset/` — (not included) Place your dataset here
  - `models/` — Saved model directory after training

Dataset expectations
Place audio WAV/MP3 files under the following structure for training:

```
dataset/
  human/
    speaker1_001.wav
    speaker2_001.wav
    ...
  ai/
    generated_001.wav
    generated_002.wav
    ...
```

Notes on audio handling
- Audio files are resampled to 22050 Hz.
- We compute a log-mel spectrogram with `n_mels=64` and fix the time frames to `MAX_FRAMES=128` by padding/truncating.
- This makes input tensors fixed-size and suitable for a small CNN.

Quickstart (local)
1. Install Python 3.11 and create a venv:

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate
```

2. Install Python dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

3. (Optional) Prepare dataset and train a model:

```bash
# Place your data under dataset/human and dataset/ai
python train.py
```

4. Start the backend server:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

5. Open the simple frontend at:

- http://127.0.0.1:8000/ (served by FastAPI static files)

Or open `simple_frontend/index.html` directly in the browser for a hostless test (no model inference without backend).

Deployment notes
- Render: Use a Python environment with TensorFlow support (use `tensorflow-cpu`), or pretrain the model locally and include the `models/vad_cnn` folder in the deployment.
- Keep an eye on runtime memory when using TensorFlow on small instances.

If you want, I can:
- Add a `/train` API endpoint to start training on the server (not recommended in production).
- Add a small example dataset or unit tests.
- Integrate the React frontend instead of the simple HTML demo.
