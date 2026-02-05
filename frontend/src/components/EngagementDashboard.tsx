'use client';

import React from 'react';
import {
  Chart as ChartJS,
  ArcElement,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
} from 'chart.js';
import { Doughnut, Bar } from 'react-chartjs-2';
import { Card } from '@/components/ui/Card';
import { Users, Clock, MessageSquare, AlertTriangle } from 'lucide-react';

ChartJS.register(
  ArcElement,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
);

interface EngagementDashboardProps {
  data: {
    speaker_count: number;
    duration_seconds: number;
    speaking_time: Record<string, number>;
    talk_ratio: Record<string, number>;
    turn_count: Record<string, number>;
    average_turn_length: Record<string, number>;
    engagement_scores: Record<string, number>;
    interruptions: any[];
    speaker_roles: Record<string, string>;
  };
}

const speakerColors = [
  'rgba(59, 130, 246, 0.8)',
  'rgba(34, 197, 94, 0.8)',
  'rgba(168, 85, 247, 0.8)',
  'rgba(249, 115, 22, 0.8)',
  'rgba(236, 72, 153, 0.8)',
  'rgba(20, 184, 166, 0.8)',
];

export function EngagementDashboard({ data }: EngagementDashboardProps) {
  const speakers = Object.keys(data.speaking_time || {});

  const formatDuration = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}m ${secs}s`;
  };

  // Talk ratio doughnut chart
  const talkRatioData = {
    labels: speakers.map((s) => s.replace('_', ' ')),
    datasets: [
      {
        data: speakers.map((s) => data.talk_ratio[s] || 0),
        backgroundColor: speakerColors.slice(0, speakers.length),
        borderWidth: 0,
      },
    ],
  };

  // Turn count bar chart
  const turnCountData = {
    labels: speakers.map((s) => s.replace('_', ' ')),
    datasets: [
      {
        label: 'Number of Turns',
        data: speakers.map((s) => data.turn_count[s] || 0),
        backgroundColor: speakerColors.slice(0, speakers.length),
        borderRadius: 4,
      },
    ],
  };

  // Engagement scores bar chart
  const engagementData = {
    labels: speakers.map((s) => s.replace('_', ' ')),
    datasets: [
      {
        label: 'Engagement Score',
        data: speakers.map((s) => data.engagement_scores[s] || 0),
        backgroundColor: speakerColors.slice(0, speakers.length),
        borderRadius: 4,
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        display: false,
      },
    },
    scales: {
      y: {
        beginAtZero: true,
      },
    },
  };

  const doughnutOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: 'right' as const,
      },
    },
    cutout: '60%',
  };

  return (
    <div className="space-y-6">
      {/* Stats Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          icon={<Users className="h-5 w-5 text-blue-500" />}
          label="Speakers"
          value={data.speaker_count.toString()}
        />
        <StatCard
          icon={<Clock className="h-5 w-5 text-green-500" />}
          label="Duration"
          value={formatDuration(data.duration_seconds)}
        />
        <StatCard
          icon={<MessageSquare className="h-5 w-5 text-purple-500" />}
          label="Total Turns"
          value={Object.values(data.turn_count || {})
            .reduce((a, b) => a + b, 0)
            .toString()}
        />
        <StatCard
          icon={<AlertTriangle className="h-5 w-5 text-orange-500" />}
          label="Interruptions"
          value={data.interruptions?.length.toString() || '0'}
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Talk Ratio */}
        <Card>
          <h3 className="font-semibold text-slate-900 mb-4">Talk Ratio</h3>
          <div className="h-64">
            <Doughnut data={talkRatioData} options={doughnutOptions} />
          </div>
        </Card>

        {/* Turn Count */}
        <Card>
          <h3 className="font-semibold text-slate-900 mb-4">Speaking Turns</h3>
          <div className="h-64">
            <Bar data={turnCountData} options={chartOptions} />
          </div>
        </Card>
      </div>

      {/* Engagement Scores */}
      <Card>
        <h3 className="font-semibold text-slate-900 mb-4">Engagement Scores</h3>
        <div className="h-64">
          <Bar data={engagementData} options={chartOptions} />
        </div>
      </Card>

      {/* Speaker Details */}
      <Card>
        <h3 className="font-semibold text-slate-900 mb-4">Speaker Details</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b">
                <th className="text-left py-2 px-3 font-medium text-slate-600">
                  Speaker
                </th>
                <th className="text-left py-2 px-3 font-medium text-slate-600">
                  Role
                </th>
                <th className="text-right py-2 px-3 font-medium text-slate-600">
                  Speaking Time
                </th>
                <th className="text-right py-2 px-3 font-medium text-slate-600">
                  Talk %
                </th>
                <th className="text-right py-2 px-3 font-medium text-slate-600">
                  Turns
                </th>
                <th className="text-right py-2 px-3 font-medium text-slate-600">
                  Avg Turn
                </th>
                <th className="text-right py-2 px-3 font-medium text-slate-600">
                  Score
                </th>
              </tr>
            </thead>
            <tbody>
              {speakers.map((speaker, index) => (
                <tr key={speaker} className="border-b last:border-0">
                  <td className="py-2 px-3">
                    <div className="flex items-center">
                      <div
                        className="h-3 w-3 rounded-full mr-2"
                        style={{ backgroundColor: speakerColors[index] }}
                      />
                      {speaker.replace('_', ' ')}
                    </div>
                  </td>
                  <td className="py-2 px-3 text-slate-500 capitalize">
                    {data.speaker_roles?.[speaker]?.replace('_', ' ') || '-'}
                  </td>
                  <td className="py-2 px-3 text-right">
                    {formatDuration(data.speaking_time[speaker] || 0)}
                  </td>
                  <td className="py-2 px-3 text-right">
                    {(data.talk_ratio[speaker] || 0).toFixed(1)}%
                  </td>
                  <td className="py-2 px-3 text-right">
                    {data.turn_count[speaker] || 0}
                  </td>
                  <td className="py-2 px-3 text-right">
                    {(data.average_turn_length[speaker] || 0).toFixed(1)}s
                  </td>
                  <td className="py-2 px-3 text-right font-medium">
                    {(data.engagement_scores[speaker] || 0).toFixed(0)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Interruptions */}
      {data.interruptions?.length > 0 && (
        <Card>
          <h3 className="font-semibold text-slate-900 mb-4">Interruptions</h3>
          <div className="space-y-2">
            {data.interruptions.slice(0, 10).map((interruption, index) => (
              <div
                key={index}
                className="flex items-center justify-between p-2 bg-slate-50 rounded"
              >
                <div className="text-sm">
                  <span className="font-medium">
                    {interruption.interrupting_speaker.replace('_', ' ')}
                  </span>
                  <span className="text-slate-500"> interrupted </span>
                  <span className="font-medium">
                    {interruption.interrupted_speaker.replace('_', ' ')}
                  </span>
                </div>
                <span className="text-xs text-slate-500">
                  at {Math.floor(interruption.time / 60)}:
                  {String(Math.floor(interruption.time % 60)).padStart(2, '0')}
                </span>
              </div>
            ))}
            {data.interruptions.length > 10 && (
              <p className="text-sm text-slate-500 text-center">
                +{data.interruptions.length - 10} more interruptions
              </p>
            )}
          </div>
        </Card>
      )}
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <Card padding="sm">
      <div className="flex items-center space-x-3">
        <div className="p-2 bg-slate-100 rounded-lg">{icon}</div>
        <div>
          <p className="text-xs text-slate-500">{label}</p>
          <p className="text-lg font-semibold text-slate-900">{value}</p>
        </div>
      </div>
    </Card>
  );
}
