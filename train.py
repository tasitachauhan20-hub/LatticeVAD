"""
Training script for the VAD CNN model.

Expected dataset layout (see README):
 dataset/
   human/
     *.wav
   ai/
     *.wav

This script extracts log-mel features, pads/truncates to fixed frames, trains a small CNN,
and saves the model to `models/vad_cnn`.
"""

import os
import glob
import numpy as np
from sklearn.model_selection import train_test_split
from tensorflow.keras.callbacks import ModelCheckpoint, ReduceLROnPlateau

from model import make_cnn_model
import librosa
import joblib

DATA_DIR = 'dataset'
MODEL_DIR = 'models/vad_cnn'
N_MELS = 64
MAX_FRAMES = 128
SR = 22050


def extract_log_mel_from_file(path):
    y, sr = librosa.load(path, sr=SR, mono=True)
    mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=N_MELS, fmax=8000)
    log_mel = librosa.power_to_db(mel, ref=np.max)
    log_mel = (log_mel - log_mel.mean()) / (log_mel.std() + 1e-6)
    if log_mel.shape[1] < MAX_FRAMES:
        pad = MAX_FRAMES - log_mel.shape[1]
        log_mel = np.pad(log_mel, ((0,0),(0,pad)), mode='constant')
    else:
        log_mel = log_mel[:, :MAX_FRAMES]
    return log_mel.astype('float32')


def load_dataset(max_files_per_class: int = None):
    X = []
    y = []

    human_files = glob.glob(os.path.join(DATA_DIR, 'human', '*'))
    ai_files = glob.glob(os.path.join(DATA_DIR, 'ai', '*'))

    if max_files_per_class:
        human_files = human_files[:max_files_per_class]
        ai_files = ai_files[:max_files_per_class]

    print(f'Found {len(human_files)} human and {len(ai_files)} ai samples')

    for p in human_files:
        try:
            X.append(extract_log_mel_from_file(p))
            y.append(0)
        except Exception as e:
            print('Skipping', p, e)

    for p in ai_files:
        try:
            X.append(extract_log_mel_from_file(p))
            y.append(1)
        except Exception as e:
            print('Skipping', p, e)

    X = np.array(X)
    y = np.array(y)
    return X, y


if __name__ == '__main__':
    X, y = load_dataset()
    if len(X) == 0:
        print('No data found. Place samples in dataset/human and dataset/ai')
        exit(1)

    X = np.expand_dims(X, -1)  # (N, n_mels, frames, 1)

    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.15, random_state=42, stratify=y)

    model = make_cnn_model(input_shape=X_train.shape[1:])
    os.makedirs(MODEL_DIR, exist_ok=True)

    chk = ModelCheckpoint(os.path.join(MODEL_DIR, 'best.h5'), save_best_only=True, monitor='val_loss')
    rlr = ReduceLROnPlateau(monitor='val_loss', factor=0.5, patience=3)

    model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=20,
        batch_size=16,
        callbacks=[chk, rlr]
    )

    # Save full model
    model.save(MODEL_DIR)
    print('Model saved to', MODEL_DIR)
*** End Patch