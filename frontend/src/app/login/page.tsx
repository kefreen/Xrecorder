'use client';

import { useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { useAuth } from '@/lib/auth';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { FileAudio } from 'lucide-react';

export default function LoginPage() {
  const searchParams = useSearchParams();
  const { login, handleCallback, isLoading, isAuthenticated } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  // Handle OAuth callback
  useEffect(() => {
    const code = searchParams.get('code');
    const state = searchParams.get('state');
    const errorParam = searchParams.get('error');

    if (errorParam) {
      setError('Authentication was cancelled or failed. Please try again.');
      return;
    }

    if (code) {
      setIsProcessing(true);
      handleCallback(code, state || undefined)
        .catch((err) => {
          setError('Failed to complete authentication. Please try again.');
          console.error(err);
        })
        .finally(() => {
          setIsProcessing(false);
        });
    }
  }, [searchParams, handleCallback]);

  // Redirect if already authenticated
  useEffect(() => {
    if (isAuthenticated && !isProcessing) {
      window.location.href = '/';
    }
  }, [isAuthenticated, isProcessing]);

  const handleLogin = async () => {
    setError(null);
    try {
      await login();
    } catch (err) {
      setError('Failed to initiate login. Please try again.');
    }
  };

  if (isLoading || isProcessing) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="text-center">
          <div className="spinner h-8 w-8 mx-auto mb-4" />
          <p className="text-slate-600">
            {isProcessing ? 'Completing sign in...' : 'Loading...'}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 px-4">
      <Card className="w-full max-w-md">
        <div className="text-center mb-8">
          {/* Logo */}
          <div className="inline-flex items-center justify-center h-16 w-16 bg-primary-100 rounded-xl mb-4">
            <FileAudio className="h-8 w-8 text-primary-600" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900">Welcome to Xrecorder</h1>
          <p className="text-slate-600 mt-2">
            AI-powered audio and video transcription with insights
          </p>
        </div>

        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-sm text-red-600">{error}</p>
          </div>
        )}

        <Button
          onClick={handleLogin}
          className="w-full"
          size="lg"
          leftIcon={
            <svg className="h-5 w-5" viewBox="0 0 24 24">
              <path
                fill="currentColor"
                d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
              />
              <path
                fill="currentColor"
                d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
              />
              <path
                fill="currentColor"
                d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
              />
              <path
                fill="currentColor"
                d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
              />
            </svg>
          }
        >
          Sign in with Google
        </Button>

        <p className="text-center text-sm text-slate-500 mt-6">
          By signing in, you agree to our terms of service and privacy policy.
        </p>
      </Card>
    </div>
  );
}
