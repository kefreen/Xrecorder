'use client';

import React, { createContext, useContext } from 'react';

// Default system user (no authentication required)
const DEFAULT_USER = {
  id: 'system',
  email: 'system@xrecorder.app',
  name: 'Sistema',
  role: 'admin',
};

interface User {
  id: string;
  email: string;
  name: string;
  picture?: string;
  role: string;
}

interface AuthContextType {
  user: User;
  isLoading: boolean;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  // Always authenticated with default user
  const value: AuthContextType = {
    user: DEFAULT_USER,
    isLoading: false,
    isAuthenticated: true,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

// HOC for protected routes - now just renders the component directly
export function withAuth<P extends object>(
  Component: React.ComponentType<P>
): React.FC<P> {
  return function AuthenticatedComponent(props: P) {
    return <Component {...props} />;
  };
}

// HOC for admin-only routes - now just renders the component directly
export function withAdmin<P extends object>(
  Component: React.ComponentType<P>
): React.FC<P> {
  return function AdminComponent(props: P) {
    return <Component {...props} />;
  };
}
