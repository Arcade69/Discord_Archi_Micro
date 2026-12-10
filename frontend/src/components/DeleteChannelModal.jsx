import { useState } from "react";
import { Modal } from "./Modal";

// Confirmation avant de supprimer un salon : l'action est définitive (messages compris).
export function DeleteChannelModal({ open, channel, onConfirm, onClose }) {
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleConfirm = async () => {
    setError("");
    setLoading(true);
    try {
      await onConfirm();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal open={open} title="Supprimer le salon" onClose={onClose}>
      <p>
        Supprimer <strong>#{channel?.name}</strong> ? Tous ses messages seront perdus.
      </p>
      {error && <p className="modal-error">{error}</p>}

      <div className="modal-actions">
        <button type="button" className="modal-button modal-button-secondary" onClick={onClose}>
          Annuler
        </button>
        <button
          type="button"
          className="modal-button modal-button-danger"
          onClick={handleConfirm}
          disabled={loading}
        >
          {loading ? "Suppression…" : "Supprimer"}
        </button>
      </div>
    </Modal>
  );
}

export default DeleteChannelModal;
