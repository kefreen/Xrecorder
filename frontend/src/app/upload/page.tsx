'use client';

import { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { useRouter } from 'next/navigation';
import { useMutation } from '@tanstack/react-query';
import { uploadApi } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { Upload, FileAudio, X, Check, AlertCircle } from 'lucide-react';

const languageOptions = [
  { value: 'pt-BR', label: 'Portuguese (Brazil)' },
  { value: 'en-US', label: 'English (US)' },
  { value: 'es-PE', label: 'Spanish (Peru)' },
];

interface UploadFile {
  file: File;
  progress: number;
  status: 'pending' | 'uploading' | 'success' | 'error';
  error?: string;
  transcriptionId?: string;
}

export default function UploadPage() {
  const router = useRouter();
  const { user, isLoading: authLoading } = useAuth();
  const [files, setFiles] = useState<UploadFile[]>([]);
  const [language, setLanguage] = useState('pt-BR');

  const uploadMutation = useMutation({
    mutationFn: async (uploadFile: UploadFile) => {
      const response = await uploadApi.uploadFile(
        uploadFile.file,
        language,
        (progress) => {
          setFiles((prev) =>
            prev.map((f) =>
              f.file === uploadFile.file ? { ...f, progress } : f
            )
          );
        }
      );
      return response.data;
    },
    onSuccess: (data, uploadFile) => {
      setFiles((prev) =>
        prev.map((f) =>
          f.file === uploadFile.file
            ? { ...f, status: 'success', transcriptionId: data.id }
            : f
        )
      );
    },
    onError: (error: any, uploadFile) => {
      setFiles((prev) =>
        prev.map((f) =>
          f.file === uploadFile.file
            ? {
                ...f,
                status: 'error',
                error: error.response?.data?.detail || 'Upload failed',
              }
            : f
        )
      );
    },
  });

  const onDrop = useCallback((acceptedFiles: File[]) => {
    const newFiles: UploadFile[] = acceptedFiles.map((file) => ({
      file,
      progress: 0,
      status: 'pending',
    }));
    setFiles((prev) => [...prev, ...newFiles]);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'audio/*': ['.mp3', '.wav', '.m4a', '.ogg'],
      'video/*': ['.mp4', '.webm'],
    },
    maxSize: 500 * 1024 * 1024, // 500MB
  });

  const removeFile = (file: File) => {
    setFiles((prev) => prev.filter((f) => f.file !== file));
  };

  const uploadAll = async () => {
    const pendingFiles = files.filter((f) => f.status === 'pending');

    for (const uploadFile of pendingFiles) {
      setFiles((prev) =>
        prev.map((f) =>
          f.file === uploadFile.file ? { ...f, status: 'uploading' } : f
        )
      );
      await uploadMutation.mutateAsync(uploadFile);
    }
  };

  const hasCompleted = files.some((f) => f.status === 'success');
  const hasPending = files.some((f) => f.status === 'pending');
  const isUploading = files.some((f) => f.status === 'uploading');

  if (authLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="spinner h-8 w-8" />
      </div>
    );
  }

  if (!user) {
    router.push('/login');
    return null;
  }

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">Upload</h1>
        <p className="text-slate-600 mt-1">
          Upload audio or video files for transcription
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Upload Area */}
        <div className="lg:col-span-2">
          <Card>
            {/* Dropzone */}
            <div
              {...getRootProps()}
              className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
                isDragActive
                  ? 'border-primary-500 bg-primary-50'
                  : 'border-slate-300 hover:border-primary-400'
              }`}
            >
              <input {...getInputProps()} />
              <Upload className="h-12 w-12 mx-auto text-slate-400 mb-4" />
              {isDragActive ? (
                <p className="text-primary-600 font-medium">
                  Drop the files here...
                </p>
              ) : (
                <>
                  <p className="text-slate-600 font-medium">
                    Drag and drop files here, or click to select
                  </p>
                  <p className="text-slate-400 text-sm mt-2">
                    Supports MP3, WAV, M4A, MP4, WebM (max 500MB)
                  </p>
                </>
              )}
            </div>

            {/* File List */}
            {files.length > 0 && (
              <div className="mt-6 space-y-3">
                {files.map((uploadFile) => (
                  <FileItem
                    key={uploadFile.file.name + uploadFile.file.size}
                    uploadFile={uploadFile}
                    onRemove={() => removeFile(uploadFile.file)}
                    onViewTranscription={() =>
                      router.push(`/transcriptions/${uploadFile.transcriptionId}`)
                    }
                  />
                ))}
              </div>
            )}

            {/* Actions */}
            {files.length > 0 && (
              <div className="mt-6 flex justify-between items-center">
                <Button
                  variant="secondary"
                  onClick={() => setFiles([])}
                  disabled={isUploading}
                >
                  Clear All
                </Button>
                <div className="space-x-3">
                  {hasCompleted && (
                    <Button
                      variant="secondary"
                      onClick={() => router.push('/transcriptions')}
                    >
                      View Transcriptions
                    </Button>
                  )}
                  {hasPending && (
                    <Button onClick={uploadAll} isLoading={isUploading}>
                      {isUploading ? 'Uploading...' : `Upload ${files.filter(f => f.status === 'pending').length} File(s)`}
                    </Button>
                  )}
                </div>
              </div>
            )}
          </Card>
        </div>

        {/* Settings */}
        <div>
          <Card>
            <h3 className="text-lg font-semibold mb-4">Settings</h3>
            <Select
              label="Language"
              options={languageOptions}
              value={language}
              onChange={setLanguage}
              helperText="Select the primary language of the audio"
            />
          </Card>

          <Card className="mt-6">
            <h3 className="text-lg font-semibold mb-4">Tips</h3>
            <ul className="space-y-2 text-sm text-slate-600">
              <li className="flex items-start">
                <Check className="h-4 w-4 text-green-500 mr-2 mt-0.5" />
                Clear audio quality improves transcription accuracy
              </li>
              <li className="flex items-start">
                <Check className="h-4 w-4 text-green-500 mr-2 mt-0.5" />
                Multiple speakers will be automatically detected
              </li>
              <li className="flex items-start">
                <Check className="h-4 w-4 text-green-500 mr-2 mt-0.5" />
                Processing time depends on file length
              </li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}

function FileItem({
  uploadFile,
  onRemove,
  onViewTranscription,
}: {
  uploadFile: UploadFile;
  onRemove: () => void;
  onViewTranscription: () => void;
}) {
  const { file, progress, status, error } = uploadFile;

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="flex items-center p-3 bg-slate-50 rounded-lg">
      <FileAudio className="h-8 w-8 text-slate-400 mr-3" />

      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-slate-900 truncate">
          {file.name}
        </p>
        <p className="text-xs text-slate-500">{formatSize(file.size)}</p>

        {status === 'uploading' && (
          <div className="mt-2">
            <div className="w-full bg-slate-200 rounded-full h-1.5">
              <div
                className="bg-primary-600 h-1.5 rounded-full transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="text-xs text-slate-500 mt-1">{progress}%</p>
          </div>
        )}

        {status === 'error' && (
          <p className="text-xs text-red-600 mt-1 flex items-center">
            <AlertCircle className="h-3 w-3 mr-1" />
            {error}
          </p>
        )}
      </div>

      <div className="ml-3 flex items-center space-x-2">
        {status === 'success' && (
          <>
            <Check className="h-5 w-5 text-green-500" />
            <Button size="sm" variant="ghost" onClick={onViewTranscription}>
              View
            </Button>
          </>
        )}
        {status === 'pending' && (
          <button
            onClick={onRemove}
            className="p-1 hover:bg-slate-200 rounded transition-colors"
          >
            <X className="h-4 w-4 text-slate-500" />
          </button>
        )}
        {status === 'uploading' && (
          <div className="spinner h-5 w-5" />
        )}
      </div>
    </div>
  );
}
