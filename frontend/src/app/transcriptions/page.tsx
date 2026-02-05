'use client';

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { transcriptionApi } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Select } from '@/components/ui/Select';
import { ConfirmModal } from '@/components/ui/Modal';
import {
  FileAudio,
  Clock,
  Users,
  Trash2,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Eye,
} from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';

const statusOptions = [
  { value: '', label: 'All Status' },
  { value: 'pending', label: 'Pending' },
  { value: 'processing', label: 'Processing' },
  { value: 'transcribing', label: 'Transcribing' },
  { value: 'analyzing', label: 'Analyzing' },
  { value: 'completed', label: 'Completed' },
  { value: 'failed', label: 'Failed' },
];

export default function TranscriptionsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, isLoading: authLoading } = useAuth();

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [deleteId, setDeleteId] = useState<string | null>(null);

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['transcriptions', page, statusFilter],
    queryFn: () =>
      transcriptionApi.list({
        page,
        page_size: 10,
        status: statusFilter || undefined,
      }).then((res) => res.data),
    enabled: !!user,
    refetchInterval: 10000, // Poll every 10 seconds for status updates
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => transcriptionApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transcriptions'] });
      setDeleteId(null);
    },
  });

  const retryMutation = useMutation({
    mutationFn: (id: string) => transcriptionApi.retry(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transcriptions'] });
    },
  });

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

  const transcriptions = data?.items || [];
  const totalPages = data?.total_pages || 1;

  return (
    <div>
      <div className="flex justify-between items-center mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Transcriptions</h1>
          <p className="text-slate-600 mt-1">
            View and manage your transcriptions
          </p>
        </div>
        <div className="flex items-center space-x-4">
          <Select
            options={statusOptions}
            value={statusFilter}
            onChange={(value) => {
              setStatusFilter(value);
              setPage(1);
            }}
            className="w-40"
          />
          <Button variant="secondary" onClick={() => refetch()}>
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh
          </Button>
          <Button onClick={() => router.push('/upload')}>
            Upload New
          </Button>
        </div>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-12">
          <div className="spinner h-8 w-8" />
        </div>
      ) : transcriptions.length === 0 ? (
        <Card className="text-center py-12">
          <FileAudio className="h-12 w-12 text-slate-400 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-slate-900">
            No transcriptions yet
          </h3>
          <p className="text-slate-600 mt-2">
            Upload your first audio or video file to get started
          </p>
          <Button className="mt-4" onClick={() => router.push('/upload')}>
            Upload File
          </Button>
        </Card>
      ) : (
        <>
          <div className="space-y-4">
            {transcriptions.map((transcription: any) => (
              <TranscriptionCard
                key={transcription.id}
                transcription={transcription}
                onView={() => router.push(`/transcriptions/${transcription.id}`)}
                onDelete={() => setDeleteId(transcription.id)}
                onRetry={() => retryMutation.mutate(transcription.id)}
                isRetrying={retryMutation.isPending}
              />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex justify-center items-center space-x-4 mt-8">
              <Button
                variant="secondary"
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
              >
                <ChevronLeft className="h-4 w-4 mr-1" />
                Previous
              </Button>
              <span className="text-slate-600">
                Page {page} of {totalPages}
              </span>
              <Button
                variant="secondary"
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
              >
                Next
                <ChevronRight className="h-4 w-4 ml-1" />
              </Button>
            </div>
          )}
        </>
      )}

      {/* Delete Confirmation Modal */}
      <ConfirmModal
        isOpen={!!deleteId}
        onClose={() => setDeleteId(null)}
        onConfirm={() => deleteId && deleteMutation.mutate(deleteId)}
        title="Delete Transcription"
        message="Are you sure you want to delete this transcription? This action cannot be undone."
        confirmText="Delete"
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}

function TranscriptionCard({
  transcription,
  onView,
  onDelete,
  onRetry,
  isRetrying,
}: {
  transcription: any;
  onView: () => void;
  onDelete: () => void;
  onRetry: () => void;
  isRetrying: boolean;
}) {
  const formatDuration = (seconds: number) => {
    if (!seconds) return '-';
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <Card className="hover:shadow-md transition-shadow">
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <div className="p-3 bg-slate-100 rounded-lg">
            <FileAudio className="h-6 w-6 text-slate-600" />
          </div>
          <div>
            <h3 className="font-semibold text-slate-900">
              {transcription.original_filename}
            </h3>
            <div className="flex items-center space-x-4 text-sm text-slate-500 mt-1">
              <span className="flex items-center">
                <Clock className="h-4 w-4 mr-1" />
                {formatDuration(transcription.audio_duration_seconds)}
              </span>
              {transcription.speaker_count && (
                <span className="flex items-center">
                  <Users className="h-4 w-4 mr-1" />
                  {transcription.speaker_count} speakers
                </span>
              )}
              <span>
                {formatDistanceToNow(new Date(transcription.created_at), {
                  addSuffix: true,
                })}
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <Badge status={transcription.status} />

          {transcription.status === 'completed' && (
            <Button variant="secondary" size="sm" onClick={onView}>
              <Eye className="h-4 w-4 mr-1" />
              View
            </Button>
          )}

          {transcription.status === 'failed' && (
            <Button
              variant="secondary"
              size="sm"
              onClick={onRetry}
              isLoading={isRetrying}
            >
              <RefreshCw className="h-4 w-4 mr-1" />
              Retry
            </Button>
          )}

          <Button variant="ghost" size="sm" onClick={onDelete}>
            <Trash2 className="h-4 w-4 text-slate-500" />
          </Button>
        </div>
      </div>

      {transcription.error_message && (
        <div className="mt-4 p-3 bg-red-50 rounded-lg">
          <p className="text-sm text-red-600">{transcription.error_message}</p>
        </div>
      )}
    </Card>
  );
}
