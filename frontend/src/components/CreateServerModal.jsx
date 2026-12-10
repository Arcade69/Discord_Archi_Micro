import { useState } from "react";
import { Modal } from "./Modal";
import { createServer } from "../services/api";

const MAX_LENGTH = 100; // même limite que le back

// Modale « Créer un serveur » : appelle l'API puis renvoie le nouveau serveur à onCreated.
export function CreateServerModal({ open, onClose, onCreated }) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const close = () => {
    setName("");
    setError("");
    onClose();
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setError("Le nom du serveur est obligatoire");
      return;
    }

    setError("");
    setLoading(true);
    try {
      const server = await createServer(trimmed);
      setName("");
      onCreated({ ...server, role: "owner" }); // le créateur est propriétaire
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal open={open} title="Créer un serveur" onClose={close}>
      <form className="modal-form" onSubmit={handleSubmit} noValidate>
        <label className="modal-label" htmlFor="server-name">
          Nom du serveur
        </label>
        <input
          id="server-name"
          className="modal-input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={MAX_LENGTH}
          autoFocus
        />
        {error && <p className="modal-error">{error}</p>}

        <div className="modal-actions">
          <button type="button" className="modal-button modal-button-secondary" onClick={close}>
            Annuler
          </button>
          <button type="submit" className="modal-button modal-button-primary" disabled={loading}>
            {loading ? "Création…" : "Créer"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export default CreateServerModal;
