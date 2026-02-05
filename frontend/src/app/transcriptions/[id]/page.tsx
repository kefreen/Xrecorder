'use client';

import { useQuery } from '@tanstack/react-query';
import { useParams, useRouter } from 'next/navigation';
import { transcriptionApi, analyticsApi } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Card, CardHeader } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { TranscriptionViewer } from '@/components/TranscriptionViewer';
import {
  ArrowLeft,
  FileAudio,
  Clock,
  Users,
  Download,
  RefreshCw,
} from 'lucide-react';

export default function TranscriptionDetailPage() {
  const params = useParams();
  const router = useRouter();
  const { user, isLoading: authLoading } = useAuth();
  const id = params.id as string;

  const { data: transcription, isLoading } = useQuery({
    queryKey: ['transcription', id],
    queryFn: () => transcriptionApi.get(id).then((res) => res.data),
    enabled: !!user && !!id,
    refetchInterval: (data) =>
      data?.status === 'completed' || data?.status === 'failed' ? false : 5000,
  });

  const { data: insights } = useQuery({
    queryKey: ['insights', id],
    queryFn: () => analyticsApi.getAllInsights(id).then((res) => res.data),
    enabled: !!user && !!id && transcription?.status === 'completed',
  });

  if (authLoading || isLoading) {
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

  if (!transcription) {
    return (
      <div className="text-center py-12">
        <h2 className="text-xl font-semibold text-slate-900">
          Transcription not found
        </h2>
        <Button className="mt-4" onClick={() => router.push('/transcriptions')}>
          Back to Transcriptions
        </Button>
      </div>
    );
  }

  const formatDuration = (seconds: number) => {
    if (!seconds) return '-';
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <div>
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div className="flex items-center space-x-4">
          <Button
            variant="ghost"
            onClick={() => router.push('/transcriptions')}
          >
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              {transcription.original_filename}
            </h1>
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
              <Badge status={transcription.status} />
            </div>
          </div>
        </div>
        <div className="flex items-center space-x-3">
          {transcription.status === 'completed' && (
            <Button
              variant="secondary"
              onClick={() => router.push(`/analytics?id=${id}`)}
            >
              View Analytics
            </Button>
          )}
        </div>
      </div>

      {/* Processing Status */}
      {['pending', 'uploading', 'processing', 'transcribing', 'analyzing'].includes(
        transcription.status
      ) && (
        <Card className="mb-6">
          <div className="flex items-center justify-center py-8">
            <div className="text-center">
              <div className="spinner h-8 w-8 mx-auto mb-4" />
              <p className="text-slate-600">
                {transcription.status === 'transcribing'
                  ? 'Transcribing audio...'
                  : transcription.status === 'analyzing'
                  ? 'Analyzing content with AI...'
                  : 'Processing...'}
              </p>
            </div>
          </div>
        </Card>
      )}

      {/* Failed Status */}
      {transcription.status === 'failed' && (
        <Card className="mb-6 border-red-200 bg-red-50">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-red-900">Processing Failed</h3>
              <p className="text-red-700 text-sm mt-1">
                {transcription.error_message || 'An error occurred during processing'}
              </p>
            </div>
            <Button
              variant="secondary"
              onClick={() => transcriptionApi.retry(id)}
            >
              <RefreshCw className="h-4 w-4 mr-2" />
              Retry
            </Button>
          </div>
        </Card>
      )}

      {/* Completed Content */}
      {transcription.status === 'completed' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Content */}
          <div className="lg:col-span-2 space-y-6">
            {/* Transcript */}
            <Card>
              <CardHeader
                title="Transcript"
                description={`${transcription.speaker_count || 0} speakers detected`}
              />
              <TranscriptionViewer
                transcript={transcription.transcript_json}
                diarization={transcription.diarization_json}
              />
            </Card>
          </div>

          {/* Sidebar */}
          <div className="space-y-6">
            {/* Summaries */}
            <Card>
              <CardHeader title="Summaries" />
              <div className="space-y-4">
                {insights?.summaries?.executive && (
                  <SummarySection
                    title="Executive Summary"
                    content={insights.summaries.executive}
                  />
                )}
                {insights?.summaries?.commercial && (
                  <SummarySection
                    title="Commercial Summary"
                    content={insights.summaries.commercial}
                  />
                )}
                {insights?.summaries?.technical && (
                  <SummarySection
                    title="Technical Summary"
                    content={insights.summaries.technical}
                  />
                )}
              </div>
            </Card>

            {/* Entities */}
            {insights?.entities && (
              <Card>
                <CardHeader title="Extracted Entities" />
                <div className="space-y-3">
                  {insights.entities.names?.length > 0 && (
                    <EntityList title="People" items={insights.entities.names} />
                  )}
                  {insights.entities.organizations?.length > 0 && (
                    <EntityList
                      title="Organizations"
                      items={insights.entities.organizations}
                    />
                  )}
                  {insights.entities.dates?.length > 0 && (
                    <EntityList title="Dates" items={insights.entities.dates} />
                  )}
                  {insights.entities.values?.length > 0 && (
                    <EntityList title="Values" items={insights.entities.values} />
                  )}
                </div>
              </Card>
            )}

            {/* Sentiment */}
            {insights?.sentiment && (
              <Card>
                <CardHeader title="Sentiment Analysis" />
                <div className="flex items-center justify-between">
                  <span className="text-slate-600">Overall Sentiment</span>
                  <div className="flex items-center">
                    <span
                      className={`font-semibold ${
                        insights.sentiment.overall_sentiment > 0.2
                          ? 'text-green-600'
                          : insights.sentiment.overall_sentiment < -0.2
                          ? 'text-red-600'
                          : 'text-slate-600'
                      }`}
                    >
                      {insights.sentiment.overall_sentiment > 0.2
                        ? 'Positive'
                        : insights.sentiment.overall_sentiment < -0.2
                        ? 'Negative'
                        : 'Neutral'}
                    </span>
                  </div>
                </div>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function SummarySection({ title, content }: { title: string; content: string }) {
  return (
    <div>
      <h4 className="text-sm font-medium text-slate-700 mb-2">{title}</h4>
      <p className="text-sm text-slate-600 whitespace-pre-wrap">{content}</p>
    </div>
  );
}

function EntityList({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h4 className="text-sm font-medium text-slate-700 mb-2">{title}</h4>
      <div className="flex flex-wrap gap-2">
        {items.slice(0, 10).map((item, index) => (
          <span
            key={index}
            className="px-2 py-1 bg-slate-100 rounded text-sm text-slate-700"
          >
            {item}
          </span>
        ))}
        {items.length > 10 && (
          <span className="px-2 py-1 text-sm text-slate-500">
            +{items.length - 10} more
          </span>
        )}
      </div>
    </div>
  );
}
