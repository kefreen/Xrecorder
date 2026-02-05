import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { transcriptionApi } from '@/lib/api';

export function useTranscription(id: string) {
  return useQuery({
    queryKey: ['transcription', id],
    queryFn: () => transcriptionApi.get(id).then((res) => res.data),
    enabled: !!id,
    refetchInterval: (data) =>
      data?.status === 'completed' || data?.status === 'failed' ? false : 5000,
  });
}

export function useTranscriptions(params?: {
  page?: number;
  pageSize?: number;
  status?: string;
}) {
  return useQuery({
    queryKey: ['transcriptions', params],
    queryFn: () =>
      transcriptionApi
        .list({
          page: params?.page,
          page_size: params?.pageSize,
          status: params?.status,
        })
        .then((res) => res.data),
    refetchInterval: 10000,
  });
}

export function useDeleteTranscription() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => transcriptionApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transcriptions'] });
    },
  });
}

export function useRetryTranscription() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => transcriptionApi.retry(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transcriptions'] });
    },
  });
}
