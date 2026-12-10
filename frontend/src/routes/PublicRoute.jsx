import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { Loader } from "../components/Loader";

function PublicRoute() {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <Loader />;

  if (user) {
    // Déjà connecté : retour à la page demandée avant la connexion, sinon l'accueil
    const from = location.state?.from?.pathname ?? "/";
    return <Navigate to={from} replace />;
  }

  return <Outlet />;
}

export default PublicRoute;
