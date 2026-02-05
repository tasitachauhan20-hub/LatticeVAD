
import React, { useState } from 'react';

interface Base64InputProps {
  onAnalyze: (base64: string) => void;
  disabled?: boolean;
}

function looksLikeBase64(input: string) {
  const trimmed = input.replace(/\s+/g, '');
  if (!trimmed) return false;
  // Basic base64 pattern (allows padding)
  const b64regex = /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/;
  return b64regex.test(trimmed);
}

function isLikelyMp3(base64: string) {
  try {
    const bin = atob(base64.replace(/\s+/g, ''));
    if (bin.startsWith('ID3')) return true; // ID3 tag
    const b0 = bin.charCodeAt(0) & 0xff;
    const b1 = bin.charCodeAt(1) & 0xff;
    // MP3 frame sync: 0xFFEx or 0xFFFx (frame header starts with 0xFF 0xE0..0xFF)
    if (b0 === 0xff && (b1 & 0xe0) === 0xe0) return true;
    return false;
  } catch (e) {
    return false;
  }
}

export const Base64Input: React.FC<Base64InputProps> = ({ onAnalyze, disabled }) => {
  const [value, setValue] = useState('');
  const [error, setError] = useState<string | null>(null);

  const validateAndSubmit = (e?: React.FormEvent) => {
    e?.preventDefault();
    setError(null);
    const trimmed = value.trim();
    if (!trimmed) {
      setError('Please paste a base64-encoded MP3 payload.');
      return;
    }

    if (!looksLikeBase64(trimmed)) {
      setError('Input does not appear to be valid Base64. Remove whitespace and try again.');
      return;
    }

    if (!isLikelyMp3(trimmed)) {
      setError('The provided Base64 does not look like an MP3 file (missing ID3/frame headers).');
      return;
    }

    onAnalyze(trimmed);
  };

  return (
    <form onSubmit={validateAndSubmit} className="w-full space-y-4">
      <div className="relative">
        <label className="text-xs font-bold text-slate-500 uppercase tracking-[0.2em] mb-2 block">
          Paste Base64 MP3 Code
        </label>
        <textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          disabled={disabled}
          placeholder="FhgTBLEsSxLEsSxLEszEgSBI..."
          className="w-full h-40 bg-slate-950 border border-slate-700 rounded-xl p-4 font-mono text-xs text-blue-400 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 outline-none resize-none scrollbar-thin scrollbar-thumb-slate-800"
        />
        <div className="absolute bottom-3 right-3 text-[10px] text-slate-600 font-mono">
          {value.length.toLocaleString()} characters
        </div>
      </div>

      {error && (
        <div className="text-sm text-red-400 bg-red-900/10 border border-red-700/20 p-3 rounded-md font-mono">
          {error}
        </div>
      )}

      <button
        type="submit"
        disabled={disabled || !value.trim()}
        className={`w-full py-4 rounded-xl font-bold uppercase tracking-widest transition-all flex items-center justify-center gap-3 ${
          disabled || !value.trim()
            ? 'bg-slate-800 text-slate-500 cursor-not-allowed'
            : 'bg-blue-600 hover:bg-blue-500 text-white shadow-lg shadow-blue-900/20 active:scale-[0.98]'
        }`}
      >
        <i className="fa-solid fa-bolt-lightning"></i>
        Initiate Neural Analysis
      </button>
    </form>
  );
};
