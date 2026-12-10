import { useState } from "react";
import { Modal } from "./Modal";

const MAX_LENGTH = 100; // même limite que le back

// Formulaire « nom de salon » partagé par la création et le renommage.
// onSubmit(name) appelle l'API : s'il lance une erreur, elle s'affiche sous le champ.
// Le parent donne une `key` différente à chaque ouverture pour repartir de initialName.
export function ChannelNameModal({ open, title, submitLabel, initialName = "", onSubmit, onClose }) {
  const [name, setName] = useState(initialName);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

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
      await onSubmit(trimmed);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal open={open} title={title} onClose={onClose}>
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
          <button type="button" className="modal-button modal-button-secondary" onClick={onClose}>
            Annuler
          </button>
          <button type="submit" className="modal-button modal-button-primary" disabled={loading}>
            {loading ? "Patiente…" : submitLabel}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export default ChannelNameModal;
