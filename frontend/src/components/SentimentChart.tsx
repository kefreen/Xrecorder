'use client';

import React from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from 'chart.js';
import { Line } from 'react-chartjs-2';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

interface SentimentChartProps {
  timeline: {
    time: number;
    time_formatted: string;
    score: number;
    dominant_sentiment: string;
    segment_count: number;
  }[];
  overallSentiment: number;
}

export function SentimentChart({ timeline, overallSentiment }: SentimentChartProps) {
  if (!timeline.length) {
    return (
      <div className="flex items-center justify-center h-64 bg-slate-50 rounded-lg">
        <p className="text-slate-500">No sentiment data available</p>
      </div>
    );
  }

  const data = {
    labels: timeline.map((t) => t.time_formatted),
    datasets: [
      {
        label: 'Sentiment Score',
        data: timeline.map((t) => t.score),
        fill: true,
        borderColor: 'rgb(59, 130, 246)',
        backgroundColor: (context: any) => {
          const ctx = context.chart.ctx;
          const gradient = ctx.createLinearGradient(0, 0, 0, 200);
          gradient.addColorStop(0, 'rgba(59, 130, 246, 0.3)');
          gradient.addColorStop(1, 'rgba(59, 130, 246, 0)');
          return gradient;
        },
        tension: 0.4,
        pointRadius: 4,
        pointHoverRadius: 6,
        pointBackgroundColor: timeline.map((t) =>
          t.score > 0.2
            ? 'rgb(34, 197, 94)'
            : t.score < -0.2
            ? 'rgb(239, 68, 68)'
            : 'rgb(148, 163, 184)'
        ),
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        display: false,
      },
      tooltip: {
        callbacks: {
          label: (context: any) => {
            const point = timeline[context.dataIndex];
            return [
              `Score: ${point.score.toFixed(2)}`,
              `Sentiment: ${point.dominant_sentiment}`,
              `Segments: ${point.segment_count}`,
            ];
          },
        },
      },
    },
    scales: {
      y: {
        min: -1,
        max: 1,
        ticks: {
          callback: (value: number) =>
            value === 1
              ? 'Positive'
              : value === 0
              ? 'Neutral'
              : value === -1
              ? 'Negative'
              : '',
        },
        grid: {
          color: (context: any) =>
            context.tick.value === 0
              ? 'rgba(0, 0, 0, 0.2)'
              : 'rgba(0, 0, 0, 0.05)',
        },
      },
      x: {
        grid: {
          display: false,
        },
      },
    },
  };

  const getSentimentLabel = (score: number) => {
    if (score > 0.2) return { label: 'Positive', color: 'text-green-600' };
    if (score < -0.2) return { label: 'Negative', color: 'text-red-600' };
    return { label: 'Neutral', color: 'text-slate-600' };
  };

  const sentimentInfo = getSentimentLabel(overallSentiment);

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div>
          <span className="text-sm text-slate-500">Overall Sentiment</span>
          <p className={`text-xl font-semibold ${sentimentInfo.color}`}>
            {sentimentInfo.label}
          </p>
        </div>
        <div className="text-right">
          <span className="text-sm text-slate-500">Score</span>
          <p className="text-xl font-semibold">{overallSentiment.toFixed(2)}</p>
        </div>
      </div>
      <div className="h-64">
        <Line data={data} options={options as any} />
      </div>
    </div>
  );
}
