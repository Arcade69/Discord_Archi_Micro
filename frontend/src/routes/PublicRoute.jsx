import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useEffect, useState } from "react";
import { useAuth } from "../hooks/useAuth";
import { Loader } from "../components/Loader";
import { isRegistering, onRegisteringChange } from "../services/auth/registration";

function PublicRoute() {
  const { user, loading } = useAuth();
  const location = useLocation();
  const [registering, setRegistering] = useState(isRegistering);

  useEffect(() => onRegisteringChange(setRegistering), []);

  if (loading) return <Loader />;

  if (user && !registering) {
    // Déjà connecté : retour à la page demandée avant la connexion, sinon l'accueil
    const from = location.state?.from?.pathname ?? "/";
    return <Navigate to={from} replace />;
  }

  return <Outlet />;
}

export default PublicRoute;
