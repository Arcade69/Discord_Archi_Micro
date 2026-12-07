import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

function ProtectedRoute() {
  const { user, loading } = useAuth();

  if (loading) return null;

  if (user) {
    return <Outlet />;
  }

  return <Navigate to="/login" replace />; 
}

export default ProtectedRoute;