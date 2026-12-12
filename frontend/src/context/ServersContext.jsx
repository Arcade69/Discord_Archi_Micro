import { useEffect, useState } from "react";
import { getMyServers } from "../services/api";
import { ServersContext } from "./servers-context";

// Liste de mes serveurs, partagée entre la barre des serveurs et l'Accueil :
// un serveur créé d'un côté apparaît aussi de l'autre.
export function ServersProvider({ children }) {
  const [servers, setServers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    getMyServers()
      .then((data) => {
        if (!cancelled) setServers(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const addServer = (server) => setServers((list) => [...list, server]);

  // Après un renommage : on fusionne pour garder les champs que le back ne renvoie pas (ex. role)
  const updateServer = (updated) =>
    setServers((list) => list.map((s) => (s.id === updated.id ? { ...s, ...updated } : s)));

  // Après une suppression : le serveur disparaît de la barre
  const removeServer = (serverId) => setServers((list) => list.filter((s) => s.id !== serverId));

  // Recharge la liste depuis le back (ex. après avoir rejoint un serveur avec un code)
  const reloadServers = async () => setServers(await getMyServers());

  return (
    <ServersContext.Provider value={{ servers, loading, error, addServer, updateServer, removeServer, reloadServers }}>
      {children}
    </ServersContext.Provider>
  );
}
