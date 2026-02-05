'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import {
  FileAudio,
  Clock,
  CheckCircle,
  AlertCircle,
  Upload,
  TrendingUp,
} from 'lucide-react';
import Link from 'next/link';

export default function DashboardPage() {
  const { user, isLoading: authLoading } = useAuth();

  const { data: stats, isLoading } = useQuery({
    queryKey: ['dashboard-stats'],
    queryFn: () => api.get('/analytics/dashboard').then(res => res.data),
    enabled: !!user,
  });

  if (authLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="spinner h-8 w-8" />
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex flex-col items-center justify-center h-64">
        <h2 className="text-2xl font-semibold mb-4">Welcome to Xrecorder</h2>
        <p className="text-slate-600 mb-6">
          AI-powered audio and video transcription with insights
        </p>
        <Link href="/login" className="btn-primary">
          Sign in with Google
        </Link>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">Dashboard</h1>
        <p className="text-slate-600 mt-1">Welcome back, {user.name}</p>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <Card>
          <div className="flex items-center">
            <div className="p-3 bg-primary-100 rounded-lg">
              <FileAudio className="h-6 w-6 text-primary-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm text-slate-600">Total Transcriptions</p>
              <p className="text-2xl font-semibold">
                {isLoading ? '-' : stats?.total_transcriptions || 0}
              </p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="p-3 bg-green-100 rounded-lg">
              <Clock className="h-6 w-6 text-green-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm text-slate-600">Minutes Transcribed</p>
              <p className="text-2xl font-semibold">
                {isLoading ? '-' : stats?.total_minutes_transcribed || 0}
              </p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="p-3 bg-blue-100 rounded-lg">
              <CheckCircle className="h-6 w-6 text-blue-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm text-slate-600">Completed</p>
              <p className="text-2xl font-semibold">
                {isLoading ? '-' : stats?.status_breakdown?.completed || 0}
              </p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="p-3 bg-yellow-100 rounded-lg">
              <TrendingUp className="h-6 w-6 text-yellow-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm text-slate-600">Processing</p>
              <p className="text-2xl font-semibold">
                {isLoading ? '-' : (
                  (stats?.status_breakdown?.processing || 0) +
                  (stats?.status_breakdown?.transcribing || 0) +
                  (stats?.status_breakdown?.analyzing || 0)
                )}
              </p>
            </div>
          </div>
        </Card>
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <Card>
          <h3 className="text-lg font-semibold mb-4">Quick Actions</h3>
          <div className="space-y-3">
            <Link
              href="/upload"
              className="flex items-center p-3 bg-slate-50 rounded-lg hover:bg-slate-100 transition-colors"
            >
              <Upload className="h-5 w-5 text-primary-600 mr-3" />
              <span>Upload new audio/video</span>
            </Link>
            <Link
              href="/transcriptions"
              className="flex items-center p-3 bg-slate-50 rounded-lg hover:bg-slate-100 transition-colors"
            >
              <FileAudio className="h-5 w-5 text-primary-600 mr-3" />
              <span>View all transcriptions</span>
            </Link>
          </div>
        </Card>

        {/* Recent Transcriptions */}
        <Card>
          <h3 className="text-lg font-semibold mb-4">Recent Transcriptions</h3>
          {isLoading ? (
            <div className="flex justify-center py-8">
              <div className="spinner h-6 w-6" />
            </div>
          ) : stats?.recent_transcriptions?.length > 0 ? (
            <div className="space-y-3">
              {stats.recent_transcriptions.map((t: any) => (
                <Link
                  key={t.id}
                  href={`/transcriptions/${t.id}`}
                  className="flex items-center justify-between p-3 bg-slate-50 rounded-lg hover:bg-slate-100 transition-colors"
                >
                  <div className="flex items-center">
                    <FileAudio className="h-5 w-5 text-slate-400 mr-3" />
                    <span className="text-sm truncate max-w-[200px]">
                      {t.filename}
                    </span>
                  </div>
                  <Badge status={t.status} />
                </Link>
              ))}
            </div>
          ) : (
            <p className="text-slate-500 text-center py-8">
              No transcriptions yet. Upload your first file!
            </p>
          )}
        </Card>
      </div>
    </div>
  );
}
