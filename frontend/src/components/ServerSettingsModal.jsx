import { useEffect, useState } from "react";
import { Modal } from "./Modal";
import { deleteServer, getMembers, kickMember, renameServer } from "../services/api";
import "./ServerSettingsModal.css";

const MAX_LENGTH = 100; // même limite que le back

// Paramètres du serveur (propriétaire uniquement) : renommer, exclure un membre, supprimer.
// Les actions dangereuses (exclure, supprimer) passent par un écran de confirmation.
// Le parent donne une `key` par serveur pour repartir de zéro à chaque ouverture.
export function ServerSettingsModal({ open, server, onRenamed, onDeleted, onClose }) {
  // Renommer
  const [name, setName] = useState(server.name);
  const [nameError, setNameError] = useState("");
  const [nameSaved, setNameSaved] = useState(false);

  // Membres
  const [members, setMembers] = useState([]);
  const [membersLoading, setMembersLoading] = useState(true);
  const [membersError, setMembersError] = useState("");

  // Confirmation en cours : null, { type: "kick", member } ou { type: "delete" }
  const [confirm, setConfirm] = useState(null);
  const [confirmError, setConfirmError] = useState("");

  // Un seul appel à la fois : désactive les boutons pendant qu'on attend le back
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;

    getMembers(server.id)
      .then((data) => {
        if (!cancelled) setMembers(data);
      })
      .catch((err) => {
        if (!cancelled) setMembersError(err.message);
      })
      .finally(() => {
        if (!cancelled) setMembersLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [server.id]);

  const handleRename = async (event) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setNameError("Le nom du serveur est obligatoire");
      return;
    }

    setNameError("");
    setNameSaved(false);
    setLoading(true);
    try {
      const updated = await renameServer(server.id, trimmed);
      onRenamed(updated);
      setName(updated.name);
      setNameSaved(true);
    } catch (err) {
      setNameError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const askConfirm = (next) => {
    setConfirmError("");
    setConfirm(next);
  };

  // Appelé par le bouton rouge de l'écran de confirmation
  const handleConfirm = async () => {
    setConfirmError("");
    setLoading(true);
    try {
      if (confirm.type === "kick") {
        const kickedId = confirm.member.id;
        await kickMember(server.id, kickedId);
        setMembers((list) => list.filter((m) => m.id !== kickedId));
        setConfirm(null);
      } else {
        await deleteServer(server.id);
        onDeleted(); // le parent ferme la modale et quitte la page du serveur
      }
    } catch (err) {
      setConfirmError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Écran de confirmation (remplace le contenu de la modale le temps de valider)
  if (confirm) {
    const isDelete = confirm.type === "delete";
    return (
      <Modal open={open} title={isDelete ? "Supprimer le serveur" : "Exclure un membre"} onClose={onClose}>
        {isDelete ? (
          <p>
            Supprimer <strong>{server.name}</strong> ? Tous les salons et tous les messages seront
            perdus, pour tout le monde.
          </p>
        ) : (
          <p>
            Exclure <strong>{confirm.member.username}</strong> du serveur ? Cette personne pourra
            revenir seulement avec une nouvelle invitation.
          </p>
        )}
        {confirmError && <p className="modal-error">{confirmError}</p>}

        <div className="modal-actions">
          <button
            type="button"
            className="modal-button modal-button-secondary"
            onClick={() => setConfirm(null)}
          >
            Annuler
          </button>
          <button
            type="button"
            className="modal-button modal-button-danger"
            onClick={handleConfirm}
            disabled={loading}
          >
            {loading ? "Patiente…" : isDelete ? "Supprimer" : "Exclure"}
          </button>
        </div>
      </Modal>
    );
  }

  return (
    <Modal open={open} title="Paramètres du serveur" onClose={onClose}>
      {/* 1. Renommer */}
      <form className="modal-form" onSubmit={handleRename} noValidate>
        <label className="modal-label" htmlFor="server-name">
          Nom du serveur
        </label>
        <div className="settings-row">
          <input
            id="server-name"
            className="modal-input"
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              setNameSaved(false);
            }}
            maxLength={MAX_LENGTH}
          />
          <button
            type="submit"
            className="modal-button modal-button-primary"
            disabled={loading || name.trim() === server.name}
          >
            Renommer
          </button>
        </div>
        {nameError && <p className="modal-error">{nameError}</p>}
        {nameSaved && <p className="settings-success">Nom enregistré ✓</p>}
      </form>

      {/* 2. Membres : le propriétaire peut exclure les autres membres */}
      <section className="settings-section">
        <h3 className="modal-label">Membres ({members.length})</h3>
        {membersLoading && <p className="settings-muted">Chargement…</p>}
        {membersError && <p className="modal-error">{membersError}</p>}

        <ul className="settings-members">
          {members.map((member) => (
            <li key={member.id} className="settings-member">
              <span className="settings-member-name">{member.username}</span>
              {member.role === "owner" ? (
                <span className="settings-muted">Propriétaire</span>
              ) : (
                <button
                  type="button"
                  className="settings-kick"
                  onClick={() => askConfirm({ type: "kick", member })}
                  aria-label={`Exclure ${member.username}`}
                >
                  Exclure
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>

      {/* 3. Zone dangereuse */}
      <section className="settings-section settings-danger">
        <h3 className="modal-label">Zone dangereuse</h3>
        <button
          type="button"
          className="modal-button modal-button-danger"
          onClick={() => askConfirm({ type: "delete" })}
        >
          Supprimer le serveur
        </button>
      </section>

      <div className="modal-actions">
        <button type="button" className="modal-button modal-button-secondary" onClick={onClose}>
          Fermer
        </button>
      </div>
    </Modal>
  );
}

export default ServerSettingsModal;
