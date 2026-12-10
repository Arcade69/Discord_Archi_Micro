import { useState } from "react";
import { Modal } from "./Modal";
import { createInvitation } from "../services/api";

// Choix proposés : la valeur null veut dire « sans limite » côté back
const EXPIRATIONS = [
  { label: "30 minutes", seconds: 30 * 60 },
  { label: "1 heure", seconds: 60 * 60 },
  { label: "1 jour", seconds: 24 * 60 * 60 },
  { label: "7 jours", seconds: 7 * 24 * 60 * 60 },
  { label: "Jamais", seconds: null },
];
const MAX_USES = [null, 1, 5, 10, 25];

// Modale « Inviter » (propriétaire) : génère un code d'invitation et permet de le copier.
export function InviteModal({ serverId, serverName, open, onClose }) {
  const [expiration, setExpiration] = useState(1); // index dans EXPIRATIONS (1 heure)
  const [maxUses, setMaxUses] = useState(""); // "" = illimité
  const [code, setCode] = useState("");
  const [copied, setCopied] = useState(""); // "code" ou "link" : ce qui vient d'être copié
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleGenerate = async (event) => {
    event.preventDefault();
    setError("");
    setCopied("");
    setLoading(true);
    try {
      const invitation = await createInvitation(serverId, {
        expiresInSeconds: EXPIRATIONS[expiration].seconds,
        maxUses: maxUses === "" ? null : Number(maxUses),
      });
      setCode(invitation.code);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Lien à envoyer : il ouvre directement la page « Rejoindre » avec le code rempli
  const link = `${window.location.origin}/join/${code}`;

  const handleCopy = async (what) => {
    try {
      await navigator.clipboard.writeText(what === "link" ? link : code);
      setCopied(what);
    } catch {
      setError("Copie impossible : sélectionne le code et copie-le à la main.");
    }
  };

  return (
    <Modal open={open} title={`Inviter sur ${serverName}`} onClose={onClose}>
      <form className="modal-form" onSubmit={handleGenerate}>
        <label className="modal-label" htmlFor="invite-expiration">
          Expire après
        </label>
        <select
          id="invite-expiration"
          className="modal-input"
          value={expiration}
          onChange={(e) => setExpiration(Number(e.target.value))}
        >
          {EXPIRATIONS.map((option, index) => (
            <option key={option.label} value={index}>
              {option.label}
            </option>
          ))}
        </select>

        <label className="modal-label" htmlFor="invite-max-uses">
          Nombre d'utilisations
        </label>
        <select
          id="invite-max-uses"
          className="modal-input"
          value={maxUses}
          onChange={(e) => setMaxUses(e.target.value)}
        >
          {MAX_USES.map((uses) => (
            <option key={uses ?? "none"} value={uses ?? ""}>
              {uses ?? "Illimité"}
            </option>
          ))}
        </select>

        {code && (
          <div className="invite-code">
            <input className="modal-input" value={code} readOnly aria-label="Code d'invitation" />
            <button type="button" className="modal-button modal-button-primary" onClick={() => handleCopy("code")}>
              {copied === "code" ? "Copié ✓" : "Copier le code"}
            </button>
          </div>
        )}
        {code && (
          <div className="invite-code">
            <input className="modal-input" value={link} readOnly aria-label="Lien d'invitation" />
            <button type="button" className="modal-button modal-button-primary" onClick={() => handleCopy("link")}>
              {copied === "link" ? "Copié ✓" : "Copier le lien"}
            </button>
          </div>
        )}
        {error && <p className="modal-error">{error}</p>}

        <div className="modal-actions">
          <button type="button" className="modal-button modal-button-secondary" onClick={onClose}>
            Fermer
          </button>
          <button type="submit" className="modal-button modal-button-primary" disabled={loading}>
            {loading ? "Génération…" : code ? "Nouveau code" : "Générer un code"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export default InviteModal;
