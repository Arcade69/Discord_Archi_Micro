import { useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { getChannels } from "../services/api";
import { useServers } from "../hooks/useServers";
import { CreateChannelModal } from "./CreateChannelModal";
import "./ChannelList.css";

// Liste des salons du serveur ouvert, avec « + » pour en créer un (propriétaire seulement).
export function ChannelList({ serverId }) {
  const navigate = useNavigate();
  const { servers } = useServers();
  const server = servers.find((s) => s.id === serverId);
  const isOwner = server?.role === "owner";

  const [channels, setChannels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let cancelled = false;

    getChannels(serverId)
      .then((data) => {
        if (!cancelled) {
          setChannels(data);
          setError("");
        }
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
  }, [serverId]);

  const handleCreated = (channel) => {
    setChannels((list) => [...list, channel]);
    setCreating(false);
    navigate(`/servers/${serverId}/channels/${channel.id}`);
  };

  return (
    <div className="channel-panel">
      <h2 className="channel-server-name">{server?.name ?? "Serveur"}</h2>

      <div className="channel-section">
        <span className="channel-section-title">Salons textuels</span>
        {isOwner && (
          <button
            type="button"
            className="channel-add"
            onClick={() => setCreating(true)}
            title="Créer un salon"
            aria-label="Créer un salon"
          >
            +
          </button>
        )}
      </div>

      {loading && <p className="channel-status">Chargement…</p>}
      {error && <p className="channel-status channel-status-error">{error}</p>}

      <ul className="channel-list">
        {channels.map((channel) => (
          <li key={channel.id}>
            <NavLink to={`/servers/${serverId}/channels/${channel.id}`} className="channel-link">
              <span className="channel-hash" aria-hidden="true">#</span>
              {channel.name}
            </NavLink>
          </li>
        ))}
      </ul>

      <CreateChannelModal
        serverId={serverId}
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={handleCreated}
      />
    </div>
  );
}

export default ChannelList;
