'use client';

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { integrationApi } from '@/lib/api';
import { useAuth, withAdmin } from '@/lib/auth';
import { Card, CardHeader } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { ConfirmModal } from '@/components/ui/Modal';
import {
  Plug,
  RefreshCw,
  Trash2,
  ExternalLink,
  FolderOpen,
  Cloud,
} from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';

function IntegrationsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user } = useAuth();

  const [deleteId, setDeleteId] = useState<string | null>(null);

  const { data: integrations, isLoading } = useQuery({
    queryKey: ['integrations'],
    queryFn: () => integrationApi.list().then((res) => res.data),
    enabled: !!user,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => integrationApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['integrations'] });
      setDeleteId(null);
    },
  });

  const syncMutation = useMutation({
    mutationFn: (id: string) => integrationApi.sync(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['integrations'] });
    },
  });

  const handleGoogleDriveConnect = async () => {
    try {
      const response = await integrationApi.getGoogleDriveAuthUrl();
      window.location.href = response.data.auth_url;
    } catch (error) {
      console.error('Failed to get Google Drive auth URL:', error);
    }
  };

  const handleSalesforceConnect = async () => {
    try {
      const response = await integrationApi.getSalesforceAuthUrl();
      window.location.href = response.data.auth_url;
    } catch (error) {
      console.error('Failed to get Salesforce auth URL:', error);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="spinner h-8 w-8" />
      </div>
    );
  }

  const googleDriveIntegration = integrations?.items?.find(
    (i: any) => i.type === 'google_drive'
  );
  const salesforceIntegration = integrations?.items?.find(
    (i: any) => i.type === 'salesforce'
  );

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">Integrations</h1>
        <p className="text-slate-600 mt-1">
          Connect external services to enhance your workflow
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Google Drive */}
        <Card>
          <div className="flex items-start justify-between">
            <div className="flex items-center space-x-4">
              <div className="p-3 bg-blue-100 rounded-lg">
                <FolderOpen className="h-6 w-6 text-blue-600" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-slate-900">
                  Google Drive
                </h3>
                <p className="text-sm text-slate-500">
                  Import audio/video files from Drive
                </p>
              </div>
            </div>
            {googleDriveIntegration && (
              <Badge status={googleDriveIntegration.status} />
            )}
          </div>

          {googleDriveIntegration ? (
            <div className="mt-6">
              <div className="p-4 bg-slate-50 rounded-lg mb-4">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-slate-600">Last sync:</span>
                  <span className="font-medium">
                    {googleDriveIntegration.last_sync_at
                      ? formatDistanceToNow(
                          new Date(googleDriveIntegration.last_sync_at),
                          { addSuffix: true }
                        )
                      : 'Never'}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm mt-2">
                  <span className="text-slate-600">Syncs:</span>
                  <span className="font-medium">
                    {googleDriveIntegration.sync_count?.success || 0} successful,{' '}
                    {googleDriveIntegration.sync_count?.failed || 0} failed
                  </span>
                </div>
              </div>

              <div className="flex space-x-3">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => syncMutation.mutate(googleDriveIntegration.id)}
                  isLoading={syncMutation.isPending}
                >
                  <RefreshCw className="h-4 w-4 mr-2" />
                  Sync Now
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setDeleteId(googleDriveIntegration.id)}
                >
                  <Trash2 className="h-4 w-4 mr-2" />
                  Disconnect
                </Button>
              </div>
            </div>
          ) : (
            <div className="mt-6">
              <Button onClick={handleGoogleDriveConnect}>
                <ExternalLink className="h-4 w-4 mr-2" />
                Connect Google Drive
              </Button>
            </div>
          )}
        </Card>

        {/* Salesforce */}
        <Card>
          <div className="flex items-start justify-between">
            <div className="flex items-center space-x-4">
              <div className="p-3 bg-blue-100 rounded-lg">
                <Cloud className="h-6 w-6 text-blue-600" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-slate-900">
                  Salesforce
                </h3>
                <p className="text-sm text-slate-500">
                  Create tasks and notes from transcriptions
                </p>
              </div>
            </div>
            {salesforceIntegration && (
              <Badge status={salesforceIntegration.status} />
            )}
          </div>

          {salesforceIntegration ? (
            <div className="mt-6">
              <div className="p-4 bg-slate-50 rounded-lg mb-4">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-slate-600">Instance:</span>
                  <span className="font-medium truncate max-w-[200px]">
                    {salesforceIntegration.config_json?.instance_url || 'N/A'}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm mt-2">
                  <span className="text-slate-600">Object type:</span>
                  <span className="font-medium">
                    {salesforceIntegration.config_json?.object_type || 'Task'}
                  </span>
                </div>
              </div>

              <div className="flex space-x-3">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => integrationApi.testSalesforce()}
                >
                  Test Connection
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setDeleteId(salesforceIntegration.id)}
                >
                  <Trash2 className="h-4 w-4 mr-2" />
                  Disconnect
                </Button>
              </div>
            </div>
          ) : (
            <div className="mt-6">
              <Button onClick={handleSalesforceConnect}>
                <ExternalLink className="h-4 w-4 mr-2" />
                Connect Salesforce
              </Button>
            </div>
          )}
        </Card>
      </div>

      {/* Webhooks Section */}
      <Card className="mt-6">
        <CardHeader
          title="Webhooks"
          description="Coming soon - Configure webhooks for real-time notifications"
        />
        <div className="text-center py-8 text-slate-500">
          Webhook configuration will be available in a future update
        </div>
      </Card>

      {/* Delete Confirmation Modal */}
      <ConfirmModal
        isOpen={!!deleteId}
        onClose={() => setDeleteId(null)}
        onConfirm={() => deleteId && deleteMutation.mutate(deleteId)}
        title="Disconnect Integration"
        message="Are you sure you want to disconnect this integration? You'll need to re-authorize to use it again."
        confirmText="Disconnect"
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}

export default withAdmin(IntegrationsPage);
