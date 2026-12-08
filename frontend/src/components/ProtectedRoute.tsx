import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { SystemRole } from '../types';

interface ProtectedRouteProps {
  children: React.ReactNode;
  allowedRoles?: SystemRole[];
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  children,
  allowedRoles,
}) => {
  const { isAuthenticated, isLoading, user } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-20 text-xs font-medium text-slate-500">
        Verifying session credentials...
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (allowedRoles && user && !allowedRoles.includes(user.role as SystemRole)) {
    return (
      <div className="max-w-lg mx-auto mt-12 bg-white border border-rose-200 rounded-2xl p-6 text-center shadow-xs">
        <div className="w-12 h-12 rounded-full bg-rose-50 text-rose-600 flex items-center justify-center mx-auto mb-3">
          <ShieldAlert className="w-6 h-6" />
        </div>
        <h2 className="text-base font-bold text-slate-900">Access Restricted by RBAC</h2>
        <p className="text-xs text-slate-600 mt-1.5">
          Your active role (<span className="font-mono font-semibold">{user.role}</span>) does not
          have permission to access this module. Switch to an authorized role in the Sign-In portal.
        </p>
      </div>
    );
  }

  return <>{children}</>;
};
