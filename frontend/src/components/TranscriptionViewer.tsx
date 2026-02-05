'use client';

import React, { useState } from 'react';
import { clsx } from 'clsx';

interface TranscriptionViewerProps {
  transcript: any;
  diarization: any;
}

const speakerColors = [
  'bg-blue-100 text-blue-800',
  'bg-green-100 text-green-800',
  'bg-purple-100 text-purple-800',
  'bg-orange-100 text-orange-800',
  'bg-pink-100 text-pink-800',
  'bg-teal-100 text-teal-800',
];

export function TranscriptionViewer({
  transcript,
  diarization,
}: TranscriptionViewerProps) {
  const [viewMode, setViewMode] = useState<'combined' | 'speakers'>('combined');

  if (!transcript && !diarization) {
    return (
      <p className="text-slate-500 text-center py-8">
        No transcript available
      </p>
    );
  }

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  // Build conversation from diarization data
  const buildConversation = () => {
    if (!diarization?.speakers) return [];

    const allSegments: any[] = [];
    const speakers = Object.keys(diarization.speakers);

    speakers.forEach((speakerId, speakerIndex) => {
      const speakerData = diarization.speakers[speakerId];
      speakerData.segments?.forEach((segment: any) => {
        allSegments.push({
          ...segment,
          speaker_id: speakerId,
          speaker_index: speakerIndex,
        });
      });
    });

    // Sort by start time
    return allSegments.sort((a, b) => a.start_time - b.start_time);
  };

  const conversation = buildConversation();

  return (
    <div>
      {/* View Toggle */}
      {diarization?.speakers && Object.keys(diarization.speakers).length > 1 && (
        <div className="flex space-x-2 mb-4">
          <button
            onClick={() => setViewMode('combined')}
            className={clsx(
              'px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
              viewMode === 'combined'
                ? 'bg-primary-100 text-primary-700'
                : 'text-slate-600 hover:bg-slate-100'
            )}
          >
            Timeline View
          </button>
          <button
            onClick={() => setViewMode('speakers')}
            className={clsx(
              'px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
              viewMode === 'speakers'
                ? 'bg-primary-100 text-primary-700'
                : 'text-slate-600 hover:bg-slate-100'
            )}
          >
            By Speaker
          </button>
        </div>
      )}

      {/* Content */}
      {viewMode === 'combined' && conversation.length > 0 ? (
        <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2">
          {conversation.map((segment, index) => (
            <div key={index} className="flex space-x-3">
              <div className="flex-shrink-0">
                <span
                  className={clsx(
                    'inline-flex items-center justify-center h-8 w-8 rounded-full text-xs font-medium',
                    speakerColors[segment.speaker_index % speakerColors.length]
                  )}
                >
                  {segment.speaker_id.replace('Speaker_', 'S')}
                </span>
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center space-x-2 mb-1">
                  <span className="text-sm font-medium text-slate-700">
                    {segment.speaker_id.replace('_', ' ')}
                  </span>
                  <span className="text-xs text-slate-400">
                    {formatTime(segment.start_time)} - {formatTime(segment.end_time)}
                  </span>
                </div>
                <p className="text-slate-600">{segment.text}</p>
              </div>
            </div>
          ))}
        </div>
      ) : viewMode === 'speakers' && diarization?.speakers ? (
        <div className="space-y-6">
          {Object.entries(diarization.speakers).map(
            ([speakerId, data]: [string, any], index) => (
              <div key={speakerId}>
                <div className="flex items-center space-x-2 mb-3">
                  <span
                    className={clsx(
                      'inline-flex items-center justify-center h-6 w-6 rounded-full text-xs font-medium',
                      speakerColors[index % speakerColors.length]
                    )}
                  >
                    {speakerId.replace('Speaker_', 'S')}
                  </span>
                  <span className="font-medium text-slate-700">
                    {speakerId.replace('_', ' ')}
                  </span>
                  <span className="text-sm text-slate-500">
                    ({data.segments?.length || 0} segments,{' '}
                    {Math.round(data.total_time || 0)}s)
                  </span>
                </div>
                <div className="pl-8 space-y-2">
                  {data.segments?.slice(0, 5).map((segment: any, idx: number) => (
                    <div
                      key={idx}
                      className="p-2 bg-slate-50 rounded-lg text-sm"
                    >
                      <span className="text-xs text-slate-400 mr-2">
                        {formatTime(segment.start_time)}
                      </span>
                      <span className="text-slate-600">{segment.text}</span>
                    </div>
                  ))}
                  {data.segments?.length > 5 && (
                    <p className="text-sm text-slate-500 pl-2">
                      +{data.segments.length - 5} more segments
                    </p>
                  )}
                </div>
              </div>
            )
          )}
        </div>
      ) : transcript?.segments ? (
        <div className="space-y-2 max-h-[600px] overflow-y-auto pr-2">
          {transcript.segments.map((segment: any, index: number) => (
            <div key={index} className="p-2 bg-slate-50 rounded-lg">
              <span className="text-xs text-slate-400 mr-2">
                {formatTime(segment.start_time)}
              </span>
              <span className="text-slate-600">{segment.text}</span>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-slate-500 text-center py-8">
          No detailed transcript available
        </p>
      )}
    </div>
  );
}
