import { useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { getMyServers } from "../services/api";
import { CreateServerModal } from "./CreateServerModal";
import "./ServerList.css";

// Les initiales du serveur pour la pastille : "Projet Discord" -> "PD"
const initials = (name) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join("");

// Barre des serveurs : une pastille par serveur + un bouton « + » pour en créer un.
export function ServerList() {
  const navigate = useNavigate();
  const [servers, setServers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);

  // Le nouveau serveur est ajouté à la barre et on l'ouvre directement
  const handleCreated = (server) => {
    setServers((list) => [...list, server]);
    setCreating(false);
    navigate(`/servers/${server.id}`);
  };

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

  return (
    <>
    <ul className="server-list">
      <li>
        <NavLink to="/" end className="server-pill server-pill-home" title="Accueil" aria-label="Accueil">
          🏠
        </NavLink>
      </li>

      <li className="server-separator" aria-hidden="true" />

      {loading && <li className="server-status">…</li>}
      {error && (
        <li className="server-status server-status-error" title={error}>
          !
        </li>
      )}

      {servers.map((server) => (
        <li key={server.id}>
          <NavLink
            to={`/servers/${server.id}`}
            className="server-pill"
            title={server.name}
            aria-label={server.name}
          >
            {initials(server.name)}
          </NavLink>
        </li>
      ))}

      <li>
        <button
          type="button"
          className="server-pill server-pill-add"
          onClick={() => setCreating(true)}
          title="Créer un serveur"
          aria-label="Créer un serveur"
        >
          +
        </button>
      </li>
    </ul>

    <CreateServerModal
      open={creating}
      onClose={() => setCreating(false)}
      onCreated={handleCreated}
    />
    </>
  );
}

export default ServerList;
