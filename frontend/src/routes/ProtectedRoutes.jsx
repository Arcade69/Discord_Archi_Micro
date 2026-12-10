import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { Loader } from "../components/Loader";

function ProtectedRoute() {
  const { user, loading } = useAuth();
  const location = useLocation();

  // Pendant que Firebase vérifie la session : un écran de chargement plutôt qu'une page blanche
  if (loading) return <Loader />;

  if (user) {
    return <Outlet />;
  }

  // On retient la page demandée pour y revenir après la connexion
  return <Navigate to="/login" replace state={{ from: location }} />;
}

export default ProtectedRoute;
