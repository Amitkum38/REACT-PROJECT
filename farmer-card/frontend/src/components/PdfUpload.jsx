import { useCallback, useRef, useState } from 'react';

export default function PdfUpload({ onFileSelect, loading, disabled }) {
  const inputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);

  const handleFiles = useCallback(
    (files) => {
      const file = files?.[0];
      if (file && file.type === 'application/pdf') {
        onFileSelect(file);
      }
    },
    [onFileSelect]
  );

  const onDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    handleFiles(e.dataTransfer.files);
  };

  return (
    <div className="space-y-3">
      <h2 className="text-sm font-bold uppercase tracking-wide text-kisan-700">
        Step 1 — Upload Registry PDF
      </h2>
      <div
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
        onClick={() => !disabled && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition ${
          dragOver
            ? 'border-kisan-500 bg-kisan-50'
            : 'border-gray-300 bg-white hover:border-kisan-400 hover:bg-kisan-50/50'
        } ${disabled ? 'pointer-events-none opacity-50' : ''}`}
      >
        <div className="mb-3 text-4xl">📄</div>
        <p className="font-semibold text-gray-800">
          {loading ? 'Extracting farmer data…' : 'Drop Farmer Registry PDF here'}
        </p>
        <p className="mt-1 text-sm text-gray-500">or click to browse</p>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          className="hidden"
          disabled={disabled}
          onChange={(e) => handleFiles(e.target.files)}
        />
      </div>
    </div>
  );
}
