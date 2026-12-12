import { useEffect, useState } from "react";
import { NavLink, useMatch, useNavigate } from "react-router-dom";
import { createChannel, deleteChannel, getChannels, renameChannel } from "../services/api";
import { useServers } from "../hooks/useServers";
import { ChannelNameModal } from "./ChannelNameModal";
import { DeleteChannelModal } from "./DeleteChannelModal";
import { InviteModal } from "./InviteModal";
import { ServerSettingsModal } from "./ServerSettingsModal";
import "./ChannelList.css";

// Liste des salons du serveur ouvert.
// Le propriétaire peut en créer (« + »), les renommer (✏️) et les supprimer (🗑️),
// et ouvre les paramètres du serveur avec ⚙️ (renommer, exclure un membre, supprimer).
export function ChannelList({ serverId }) {
  const navigate = useNavigate();
  const { servers, updateServer, removeServer } = useServers();
  const server = servers.find((s) => s.id === serverId);
  const isOwner = server?.role === "owner";

  // Le salon ouvert, pour savoir où aller si on le supprime
  const channelMatch = useMatch("/servers/:serverId/channels/:channelId");
  const openChannelId = channelMatch?.params.channelId;

  const [channels, setChannels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Une seule modale ouverte à la fois : { type: "create" | "rename" | "delete" | "invite" | "settings", channel? }
  const [modal, setModal] = useState(null);
  const closeModal = () => setModal(null);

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

  // Chaque action appelle l'API puis met la liste à jour sans tout recharger.
  // Si l'API répond une erreur, elle remonte à la modale qui l'affiche.
  const handleCreate = async (name) => {
    const channel = await createChannel(serverId, name);
    setChannels((list) => [...list, channel]);
    closeModal();
    navigate(`/servers/${serverId}/channels/${channel.id}`);
  };

  const handleRename = async (name) => {
    const updated = await renameChannel(serverId, modal.channel.id, name);
    setChannels((list) => list.map((c) => (c.id === updated.id ? updated : c)));
    closeModal();
  };

  const handleDelete = async () => {
    const deletedId = modal.channel.id;
    await deleteChannel(serverId, deletedId);
    setChannels((list) => list.filter((c) => c.id !== deletedId));
    closeModal();
    // On était dans ce salon : retour à la page du serveur
    if (openChannelId === deletedId) navigate(`/servers/${serverId}`, { replace: true });
  };

  // Serveur supprimé : on le retire de la barre et on revient à l'accueil
  const handleServerDeleted = () => {
    closeModal();
    removeServer(serverId);
    navigate("/", { replace: true });
  };

  return (
    <div className="channel-panel">
      <div className="channel-header">
        <h2 className="channel-server-name">{server?.name ?? "Serveur"}</h2>
        {isOwner && (
          <div className="channel-header-actions">
            <button
              type="button"
              className="channel-invite"
              onClick={() => setModal({ type: "invite" })}
              title="Inviter des personnes"
            >
              Inviter
            </button>
            <button
              type="button"
              className="channel-action"
              onClick={() => setModal({ type: "settings" })}
              title="Paramètres du serveur"
              aria-label="Paramètres du serveur"
            >
              ⚙️
            </button>
          </div>
        )}
      </div>

      <div className="channel-section">
        <span className="channel-section-title">Salons textuels</span>
        {isOwner && (
          <button
            type="button"
            className="channel-add"
            onClick={() => setModal({ type: "create" })}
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
          <li key={channel.id} className="channel-item">
            <NavLink to={`/servers/${serverId}/channels/${channel.id}`} className="channel-link">
              <span className="channel-hash" aria-hidden="true">#</span>
              <span className="channel-name">{channel.name}</span>
            </NavLink>

            {isOwner && (
              <div className="channel-actions">
                <button
                  type="button"
                  className="channel-action"
                  onClick={() => setModal({ type: "rename", channel })}
                  title="Renommer le salon"
                  aria-label={`Renommer #${channel.name}`}
                >
                  ✏️
                </button>
                <button
                  type="button"
                  className="channel-action"
                  onClick={() => setModal({ type: "delete", channel })}
                  title="Supprimer le salon"
                  aria-label={`Supprimer #${channel.name}`}
                >
                  🗑️
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>

      {/* La key force une modale neuve à chaque ouverture (champ prérempli au bon nom) */}
      {(modal?.type === "create" || modal?.type === "rename") && (
        <ChannelNameModal
          key={modal.channel?.id ?? "create"}
          open
          title={modal.type === "create" ? "Créer un salon" : "Renommer le salon"}
          submitLabel={modal.type === "create" ? "Créer" : "Renommer"}
          initialName={modal.channel?.name}
          onSubmit={modal.type === "create" ? handleCreate : handleRename}
          onClose={closeModal}
        />
      )}

      {modal?.type === "invite" && (
        <InviteModal serverId={serverId} serverName={server?.name} open onClose={closeModal} />
      )}

      {modal?.type === "settings" && server && (
        <ServerSettingsModal
          key={serverId}
          open
          server={server}
          onRenamed={updateServer}
          onDeleted={handleServerDeleted}
          onClose={closeModal}
        />
      )}

      {modal?.type === "delete" && (
        <DeleteChannelModal open channel={modal.channel} onConfirm={handleDelete} onClose={closeModal} />
      )}
    </div>
  );
}

export default ChannelList;
