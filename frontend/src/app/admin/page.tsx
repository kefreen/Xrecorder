'use client';

import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { adminApi } from '@/lib/api';
import { useAuth, withAdmin } from '@/lib/auth';
import { Card, CardHeader } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import {
  Users,
  FileAudio,
  Clock,
  AlertCircle,
  CheckCircle,
  Server,
  Cpu,
} from 'lucide-react';

function AdminDashboardPage() {
  const router = useRouter();
  const { user } = useAuth();

  const { data: dashboard, isLoading } = useQuery({
    queryKey: ['admin-dashboard'],
    queryFn: () => adminApi.getDashboard().then((res) => res.data),
    enabled: !!user,
  });

  const { data: health } = useQuery({
    queryKey: ['admin-health'],
    queryFn: () => adminApi.getHealth().then((res) => res.data),
    enabled: !!user,
    refetchInterval: 30000, // 30 seconds
  });

  const { data: llmProviders } = useQuery({
    queryKey: ['admin-llm-providers'],
    queryFn: () => adminApi.getLLMProviders().then((res) => res.data),
    enabled: !!user,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="spinner h-8 w-8" />
      </div>
    );
  }

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">Admin Dashboard</h1>
        <p className="text-slate-600 mt-1">System overview and management</p>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <StatCard
          icon={<Users className="h-6 w-6 text-blue-600" />}
          label="Total Users"
          value={dashboard?.users?.total || 0}
          subValue={`${dashboard?.users?.admins || 0} admins`}
        />
        <StatCard
          icon={<FileAudio className="h-6 w-6 text-green-600" />}
          label="Transcriptions"
          value={dashboard?.transcriptions?.total || 0}
          subValue={`${dashboard?.transcriptions?.last_24h || 0} today`}
        />
        <StatCard
          icon={<Clock className="h-6 w-6 text-purple-600" />}
          label="Minutes Transcribed"
          value={dashboard?.transcriptions?.total_minutes || 0}
        />
        <StatCard
          icon={<AlertCircle className="h-6 w-6 text-orange-600" />}
          label="Failed Jobs"
          value={dashboard?.transcriptions?.by_status?.failed || 0}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* System Health */}
        <Card>
          <CardHeader
            title="System Health"
            description={health ? `Last checked: ${new Date(health.timestamp).toLocaleTimeString()}` : ''}
          />
          <div className="space-y-4">
            <HealthItem
              name="System"
              status={health?.status || 'unknown'}
            />
            {health?.components && Object.entries(health.components).map(([name, data]: [string, any]) => (
              <HealthItem
                key={name}
                name={name.charAt(0).toUpperCase() + name.slice(1)}
                status={data.status}
                error={data.error}
              />
            ))}
          </div>
        </Card>

        {/* LLM Providers */}
        <Card>
          <CardHeader
            title="LLM Providers"
            description={`Default: ${llmProviders?.default || 'N/A'}`}
          />
          <div className="space-y-3">
            {llmProviders?.providers?.map((provider: any) => (
              <div
                key={provider.name}
                className="flex items-center justify-between p-3 bg-slate-50 rounded-lg"
              >
                <div className="flex items-center space-x-3">
                  <Cpu className="h-5 w-5 text-slate-400" />
                  <div>
                    <p className="font-medium text-slate-900 capitalize">
                      {provider.name}
                    </p>
                    {provider.is_default && (
                      <p className="text-xs text-slate-500">Default provider</p>
                    )}
                  </div>
                </div>
                <Badge
                  variant={provider.available ? 'success' : 'danger'}
                >
                  {provider.available ? 'Available' : 'Unavailable'}
                </Badge>
              </div>
            ))}
          </div>
        </Card>

        {/* Status Breakdown */}
        <Card>
          <CardHeader title="Transcription Status" />
          <div className="space-y-3">
            {dashboard?.transcriptions?.by_status &&
              Object.entries(dashboard.transcriptions.by_status).map(
                ([status, count]: [string, any]) => (
                  <div
                    key={status}
                    className="flex items-center justify-between"
                  >
                    <Badge status={status} />
                    <span className="font-medium text-slate-900">{count}</span>
                  </div>
                )
              )}
          </div>
        </Card>

        {/* Quick Links */}
        <Card>
          <CardHeader title="Quick Links" />
          <div className="space-y-2">
            <QuickLink
              label="Manage Users"
              onClick={() => router.push('/admin/users')}
            />
            <QuickLink
              label="View Failed Jobs"
              onClick={() => router.push('/admin/failed')}
            />
            <QuickLink
              label="Integration Settings"
              onClick={() => router.push('/admin/integrations')}
            />
            <QuickLink
              label="System Configuration"
              onClick={() => router.push('/admin/config')}
            />
          </div>
        </Card>
      </div>
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  subValue,
}: {
  icon: React.ReactNode;
  label: string;
  value: number | string;
  subValue?: string;
}) {
  return (
    <Card>
      <div className="flex items-center">
        <div className="p-3 bg-slate-100 rounded-lg">{icon}</div>
        <div className="ml-4">
          <p className="text-sm text-slate-600">{label}</p>
          <p className="text-2xl font-semibold">{value}</p>
          {subValue && (
            <p className="text-xs text-slate-500">{subValue}</p>
          )}
        </div>
      </div>
    </Card>
  );
}

function HealthItem({
  name,
  status,
  error,
}: {
  name: string;
  status: string;
  error?: string;
}) {
  return (
    <div className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
      <div className="flex items-center space-x-3">
        {status === 'healthy' ? (
          <CheckCircle className="h-5 w-5 text-green-500" />
        ) : (
          <AlertCircle className="h-5 w-5 text-red-500" />
        )}
        <div>
          <p className="font-medium text-slate-900">{name}</p>
          {error && <p className="text-xs text-red-500">{error}</p>}
        </div>
      </div>
      <Badge variant={status === 'healthy' ? 'success' : 'danger'}>
        {status}
      </Badge>
    </div>
  );
}

function QuickLink({
  label,
  onClick,
}: {
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className="w-full text-left p-3 bg-slate-50 rounded-lg hover:bg-slate-100 transition-colors"
    >
      <span className="text-slate-700">{label}</span>
    </button>
  );
}

export default withAdmin(AdminDashboardPage);
