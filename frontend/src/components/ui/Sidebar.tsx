'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { clsx } from 'clsx';
import {
  Home,
  Upload,
  FileAudio,
  BarChart3,
  Settings,
  LogOut,
  Users,
  Plug,
} from 'lucide-react';
import { useAuth } from '@/lib/auth';

interface NavItem {
  href: string;
  label: string;
  icon: React.ReactNode;
  adminOnly?: boolean;
}

const navItems: NavItem[] = [
  { href: '/', label: 'Dashboard', icon: <Home className="h-5 w-5" /> },
  { href: '/upload', label: 'Upload', icon: <Upload className="h-5 w-5" /> },
  { href: '/transcriptions', label: 'Transcriptions', icon: <FileAudio className="h-5 w-5" /> },
  { href: '/analytics', label: 'Analytics', icon: <BarChart3 className="h-5 w-5" /> },
];

const adminItems: NavItem[] = [
  { href: '/admin', label: 'Admin', icon: <Settings className="h-5 w-5" />, adminOnly: true },
  { href: '/admin/users', label: 'Users', icon: <Users className="h-5 w-5" />, adminOnly: true },
  { href: '/admin/integrations', label: 'Integrations', icon: <Plug className="h-5 w-5" />, adminOnly: true },
];

export function Sidebar() {
  const pathname = usePathname();
  const { user, logout, isAuthenticated } = useAuth();

  const isAdmin = user?.role === 'admin';

  // Don't show sidebar on login page
  if (pathname === '/login') {
    return null;
  }

  return (
    <aside className="fixed left-0 top-0 h-screen w-64 bg-white border-r border-slate-200 flex flex-col">
      {/* Logo */}
      <div className="p-6">
        <Link href="/" className="flex items-center space-x-2">
          <div className="h-8 w-8 bg-primary-600 rounded-lg flex items-center justify-center">
            <FileAudio className="h-5 w-5 text-white" />
          </div>
          <span className="text-xl font-bold text-slate-900">Xrecorder</span>
        </Link>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-4 space-y-1">
        {isAuthenticated && (
          <>
            {navItems.map((item) => (
              <NavLink key={item.href} item={item} isActive={pathname === item.href} />
            ))}

            {isAdmin && (
              <>
                <div className="pt-4 pb-2">
                  <p className="px-3 text-xs font-semibold text-slate-400 uppercase tracking-wider">
                    Admin
                  </p>
                </div>
                {adminItems.map((item) => (
                  <NavLink key={item.href} item={item} isActive={pathname === item.href} />
                ))}
              </>
            )}
          </>
        )}
      </nav>

      {/* User section */}
      {isAuthenticated && user && (
        <div className="p-4 border-t border-slate-200">
          <div className="flex items-center space-x-3 mb-3">
            {user.picture ? (
              <img
                src={user.picture}
                alt={user.name}
                className="h-10 w-10 rounded-full"
              />
            ) : (
              <div className="h-10 w-10 bg-primary-100 rounded-full flex items-center justify-center">
                <span className="text-primary-600 font-medium">
                  {user.name.charAt(0).toUpperCase()}
                </span>
              </div>
            )}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-slate-900 truncate">
                {user.name}
              </p>
              <p className="text-xs text-slate-500 truncate">{user.email}</p>
            </div>
          </div>
          <button
            onClick={logout}
            className="flex items-center w-full px-3 py-2 text-sm text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
          >
            <LogOut className="h-4 w-4 mr-2" />
            Sign out
          </button>
        </div>
      )}
    </aside>
  );
}

function NavLink({ item, isActive }: { item: NavItem; isActive: boolean }) {
  return (
    <Link
      href={item.href}
      className={clsx(
        'flex items-center space-x-3 px-3 py-2 rounded-lg transition-colors',
        isActive
          ? 'bg-primary-50 text-primary-600'
          : 'text-slate-600 hover:bg-slate-100'
      )}
    >
      {item.icon}
      <span className="font-medium">{item.label}</span>
    </Link>
  );
}
