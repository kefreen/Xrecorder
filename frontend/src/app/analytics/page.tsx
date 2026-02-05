'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useSearchParams, useRouter } from 'next/navigation';
import { analyticsApi, transcriptionApi } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Card, CardHeader } from '@/components/ui/Card';
import { Select } from '@/components/ui/Select';
import { WordCloud } from '@/components/WordCloud';
import { SentimentChart } from '@/components/SentimentChart';
import { EngagementDashboard } from '@/components/EngagementDashboard';
import { FileAudio } from 'lucide-react';

export default function AnalyticsPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, isLoading: authLoading } = useAuth();

  const transcriptionId = searchParams.get('id');
  const [activeTab, setActiveTab] = useState<'overview' | 'sentiment' | 'engagement' | 'wordcloud'>('overview');

  // Fetch completed transcriptions for selection
  const { data: transcriptionsData } = useQuery({
    queryKey: ['transcriptions', 'completed'],
    queryFn: () =>
      transcriptionApi.list({ status: 'completed', page_size: 50 }).then((res) => res.data),
    enabled: !!user,
  });

  // Fetch analytics data for selected transcription
  const { data: insights, isLoading: insightsLoading } = useQuery({
    queryKey: ['insights', transcriptionId],
    queryFn: () => analyticsApi.getAllInsights(transcriptionId!).then((res) => res.data),
    enabled: !!user && !!transcriptionId,
  });

  const { data: wordCloudData } = useQuery({
    queryKey: ['wordcloud', transcriptionId],
    queryFn: () => analyticsApi.getWordCloud(transcriptionId!).then((res) => res.data),
    enabled: !!user && !!transcriptionId && activeTab === 'wordcloud',
  });

  const { data: sentimentData } = useQuery({
    queryKey: ['sentiment', transcriptionId],
    queryFn: () => analyticsApi.getSentimentChart(transcriptionId!).then((res) => res.data),
    enabled: !!user && !!transcriptionId && (activeTab === 'sentiment' || activeTab === 'overview'),
  });

  const { data: engagementData } = useQuery({
    queryKey: ['engagement', transcriptionId],
    queryFn: () => analyticsApi.getEngagement(transcriptionId!).then((res) => res.data),
    enabled: !!user && !!transcriptionId && (activeTab === 'engagement' || activeTab === 'overview'),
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

  const transcriptionOptions = [
    { value: '', label: 'Select a transcription...' },
    ...(transcriptionsData?.items || []).map((t: any) => ({
      value: t.id,
      label: t.original_filename,
    })),
  ];

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">Analytics</h1>
        <p className="text-slate-600 mt-1">
          Visualize insights from your transcriptions
        </p>
      </div>

      {/* Transcription Selector */}
      <Card className="mb-6">
        <div className="flex items-center space-x-4">
          <FileAudio className="h-6 w-6 text-slate-400" />
          <Select
            label="Select Transcription"
            options={transcriptionOptions}
            value={transcriptionId || ''}
            onChange={(value) => {
              if (value) {
                router.push(`/analytics?id=${value}`);
              } else {
                router.push('/analytics');
              }
            }}
            className="flex-1"
          />
        </div>
      </Card>

      {!transcriptionId ? (
        <Card className="text-center py-12">
          <FileAudio className="h-12 w-12 text-slate-400 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-slate-900">
            Select a Transcription
          </h3>
          <p className="text-slate-600 mt-2">
            Choose a completed transcription to view analytics
          </p>
        </Card>
      ) : insightsLoading ? (
        <div className="flex justify-center py-12">
          <div className="spinner h-8 w-8" />
        </div>
      ) : (
        <>
          {/* Tabs */}
          <div className="flex space-x-1 mb-6 bg-slate-100 p-1 rounded-lg w-fit">
            {[
              { id: 'overview', label: 'Overview' },
              { id: 'sentiment', label: 'Sentiment' },
              { id: 'engagement', label: 'Engagement' },
              { id: 'wordcloud', label: 'Word Cloud' },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
                  activeTab === tab.id
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Tab Content */}
          {activeTab === 'overview' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Sentiment Overview */}
              {sentimentData && (
                <Card>
                  <CardHeader
                    title="Sentiment Over Time"
                    description="Emotional tone throughout the conversation"
                  />
                  <SentimentChart
                    timeline={sentimentData.timeline}
                    overallSentiment={sentimentData.overall_sentiment}
                  />
                </Card>
              )}

              {/* Quick Stats */}
              {engagementData && (
                <Card>
                  <CardHeader
                    title="Engagement Overview"
                    description="Speaker participation metrics"
                  />
                  <div className="grid grid-cols-2 gap-4">
                    <div className="p-4 bg-slate-50 rounded-lg">
                      <p className="text-sm text-slate-500">Speakers</p>
                      <p className="text-2xl font-semibold">
                        {engagementData.speaker_count}
                      </p>
                    </div>
                    <div className="p-4 bg-slate-50 rounded-lg">
                      <p className="text-sm text-slate-500">Duration</p>
                      <p className="text-2xl font-semibold">
                        {Math.floor(engagementData.duration_seconds / 60)}m
                      </p>
                    </div>
                    <div className="p-4 bg-slate-50 rounded-lg">
                      <p className="text-sm text-slate-500">Total Turns</p>
                      <p className="text-2xl font-semibold">
                        {Object.values(engagementData.turn_count || {}).reduce(
                          (a: number, b: any) => a + b,
                          0
                        )}
                      </p>
                    </div>
                    <div className="p-4 bg-slate-50 rounded-lg">
                      <p className="text-sm text-slate-500">Interruptions</p>
                      <p className="text-2xl font-semibold">
                        {engagementData.interruptions?.length || 0}
                      </p>
                    </div>
                  </div>
                </Card>
              )}

              {/* Entities */}
              {insights?.entities && (
                <Card className="lg:col-span-2">
                  <CardHeader
                    title="Extracted Entities"
                    description="Key information mentioned in the conversation"
                  />
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    {Object.entries(insights.entities).map(
                      ([type, items]: [string, any]) =>
                        items?.length > 0 && (
                          <div key={type}>
                            <p className="text-sm font-medium text-slate-700 capitalize mb-2">
                              {type}
                            </p>
                            <div className="flex flex-wrap gap-1">
                              {items.slice(0, 5).map((item: string, i: number) => (
                                <span
                                  key={i}
                                  className="px-2 py-0.5 bg-slate-100 rounded text-xs text-slate-700"
                                >
                                  {item}
                                </span>
                              ))}
                              {items.length > 5 && (
                                <span className="text-xs text-slate-500">
                                  +{items.length - 5}
                                </span>
                              )}
                            </div>
                          </div>
                        )
                    )}
                  </div>
                </Card>
              )}
            </div>
          )}

          {activeTab === 'sentiment' && sentimentData && (
            <Card>
              <CardHeader
                title="Sentiment Analysis"
                description="Detailed sentiment timeline"
              />
              <SentimentChart
                timeline={sentimentData.timeline}
                overallSentiment={sentimentData.overall_sentiment}
              />
              <div className="mt-6 pt-6 border-t">
                <h4 className="font-medium text-slate-900 mb-3">
                  Sentiment Distribution
                </h4>
                <div className="flex space-x-4">
                  {Object.entries(sentimentData.distribution || {}).map(
                    ([label, count]: [string, any]) => (
                      <div key={label} className="flex items-center space-x-2">
                        <div
                          className={`h-3 w-3 rounded-full ${
                            label === 'positive'
                              ? 'bg-green-500'
                              : label === 'negative'
                              ? 'bg-red-500'
                              : 'bg-slate-400'
                          }`}
                        />
                        <span className="text-sm text-slate-600 capitalize">
                          {label}: {count}
                        </span>
                      </div>
                    )
                  )}
                </div>
              </div>
            </Card>
          )}

          {activeTab === 'engagement' && engagementData && (
            <EngagementDashboard data={engagementData} />
          )}

          {activeTab === 'wordcloud' && wordCloudData && (
            <Card>
              <CardHeader
                title="Word Cloud"
                description="Most frequently used words"
              />
              <WordCloud words={wordCloudData.words} width={800} height={500} />
              {wordCloudData.top_word && (
                <div className="mt-4 pt-4 border-t">
                  <p className="text-sm text-slate-600">
                    Most common word:{' '}
                    <span className="font-semibold">
                      "{wordCloudData.top_word[0]}"
                    </span>{' '}
                    ({wordCloudData.top_word[1]} occurrences)
                  </p>
                </div>
              )}
            </Card>
          )}
        </>
      )}
    </div>
  );
}
