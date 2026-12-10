import { useState } from "react";
import { Modal } from "./Modal";
import { createChannel } from "../services/api";

const MAX_LENGTH = 100; // même limite que le back

// Modale « Créer un salon » (réservée au propriétaire du serveur).
export function CreateChannelModal({ serverId, open, onClose, onCreated }) {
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
      setError("Le nom du salon est obligatoire");
      return;
    }

    setError("");
    setLoading(true);
    try {
      const channel = await createChannel(serverId, trimmed);
      setName("");
      onCreated(channel);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal open={open} title="Créer un salon" onClose={close}>
      <form className="modal-form" onSubmit={handleSubmit} noValidate>
        <label className="modal-label" htmlFor="channel-name">
          Nom du salon
        </label>
        <input
          id="channel-name"
          className="modal-input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={MAX_LENGTH}
          placeholder="nouveau-salon"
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

export default CreateChannelModal;
