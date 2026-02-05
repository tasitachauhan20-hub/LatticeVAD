
import React, { useRef, useState } from 'react';

interface AudioUploaderProps {
	onFile: (base64: string) => void;
	disabled?: boolean;
	maxSizeMB?: number;
}

export const AudioUploader: React.FC<AudioUploaderProps> = ({ onFile, disabled, maxSizeMB = 10 }) => {
	const [fileName, setFileName] = useState<string | null>(null);
	const [error, setError] = useState<string | null>(null);
	const inputRef = useRef<HTMLInputElement | null>(null);

	const handleFiles = (file: File | null) => {
		setError(null);
		if (!file) return;

		if (file.size > maxSizeMB * 1024 * 1024) {
			setError(`File too large. Max ${maxSizeMB} MB allowed.`);
			return;
		}

		const isMp3 = file.type === 'audio/mpeg' || file.name.toLowerCase().endsWith('.mp3');
		if (!isMp3) {
			setError('Only MP3 files are supported.');
			return;
		}

		setFileName(`${file.name} · ${(file.size / 1024).toFixed(0)} KB`);

		const reader = new FileReader();
		reader.onload = () => {
			const result = reader.result as string;
			// result is like: data:audio/mpeg;base64,AAAA...
			const match = result.match(/base64,(.*)$/s);
			if (!match) {
				setError('Failed to parse file into base64.');
				return;
			}
			onFile(match[1]);
		};
		reader.onerror = () => setError('Failed to read file.');
		reader.readAsDataURL(file);
	};

	const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
		const f = e.target.files?.[0] ?? null;
		handleFiles(f);
	};

	const handlePick = () => {
		setError(null);
		inputRef.current?.click();
	};

	return (
		<div className="space-y-3">
			<label className="text-[10px] font-bold text-slate-500 uppercase tracking-[0.2em] mb-2 block">1a. Upload MP3 File</label>
			<div className="flex items-center gap-3">
				<button
					type="button"
					onClick={handlePick}
					disabled={disabled}
					className={`px-4 py-2 rounded-lg text-xs font-mono transition-all border ${disabled ? 'bg-slate-800 text-slate-500 cursor-not-allowed' : 'bg-slate-900 text-slate-200 hover:bg-slate-800'}`}
				>
					Choose File
				</button>
				<div className="text-xs text-slate-400 font-mono">{fileName ?? 'No file selected'}</div>
			</div>

			{error && (
				<div className="text-sm text-red-400 bg-red-900/10 border border-red-700/20 p-3 rounded-md font-mono">{error}</div>
			)}

			<input
				ref={inputRef}
				type="file"
				accept="audio/mpeg,audio/mp3,.mp3"
				onChange={handleChange}
				className="hidden"
				aria-hidden
			/>
		</div>
	);
};
