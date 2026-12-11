import React, { useEffect } from 'react';
import { Navigate, Route, Routes, useParams } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { TenantProvider, useTenant } from './context/TenantContext';
import Navbar from './components/Navbar';
import Footer from './components/Footer';
import HomePage from './pages/HomePage';
import AuthPages from './pages/AuthPages';
import MovieDetailPage from './pages/MovieDetailPage';
import SeatSelectionPage from './pages/SeatSelectionPage';
import CheckoutPage from './pages/CheckoutPage';
import TicketDetailPage from './pages/TicketDetailPage';
import MyBookingsPage from './pages/MyBookingsPage';
import AdminDashboardPage from './pages/AdminDashboardPage';
import ScannerPage from './pages/ScannerPage';
import PlatformSetupPage from './pages/PlatformSetupPage';

function ProtectedRoute({ children, roles }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-16 text-center text-slate-400">Checking session...</div>;
  if (!user) return <Navigate to="/auth" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return children;
}

function TenantSlugHome() {
  const { slug } = useParams();
  const { resolveTheatre } = useTenant();
  useEffect(() => {
    if (slug) resolveTheatre(slug);
  }, [slug]);
  return <HomePage />;
}

export default function App() {
  return (
    <AuthProvider>
      <TenantProvider>
        <div className="min-h-screen flex flex-col bg-obsidian-950 text-slate-100">
          <Navbar />
          <main className="flex-1">
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/t/:slug" element={<TenantSlugHome />} />
              <Route path="/auth" element={<AuthPages />} />
              <Route path="/movies/:movieId" element={<MovieDetailPage />} />
              <Route path="/shows/:showId/seats" element={<SeatSelectionPage />} />
              <Route
                path="/checkout"
                element={
                  <ProtectedRoute>
                    <CheckoutPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/tickets/:bookingId"
                element={
                  <ProtectedRoute>
                    <TicketDetailPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/my-bookings"
                element={
                  <ProtectedRoute>
                    <MyBookingsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin"
                element={
                  <ProtectedRoute roles={['super_admin', 'theatre_admin', 'staff']}>
                    <AdminDashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/scanner"
                element={
                  <ProtectedRoute roles={['super_admin', 'theatre_admin', 'staff']}>
                    <ScannerPage />
                  </ProtectedRoute>
                }
              />
              <Route path="/platform-setup" element={<PlatformSetupPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </main>
          <Footer />
        </div>
      </TenantProvider>
    </AuthProvider>
  );
}
