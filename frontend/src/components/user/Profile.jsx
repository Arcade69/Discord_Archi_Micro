import { useState, useEffect } from "react";
import { isUsernameAvailable, updateUsername } from "../../services/auth/api";
import "./ProfileModal.css";

export function ProfileModal({ me, onClose, onUpdateMe }) {
  const [username, setUsername] = useState(me?.username || "");
  const [available, setAvailable] = useState(null);
  const [checking, setChecking] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Valeurs dérivées au rendu : pas besoin de les stocker dans un état
  const trimmed = username.trim();
  const needsCheck = trimmed !== "" && trimmed !== me?.username;
  const shownAvailable = needsCheck ? available : null;
  const shownChecking = needsCheck && checking;

  // Fermeture avec la touche Échap
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  // Vérification de la disponibilité du pseudo (après 400 ms sans frappe)
  useEffect(() => {
    if (!needsCheck) return undefined;

    const timer = setTimeout(async () => {
      setChecking(true);
      try {
        setAvailable(await isUsernameAvailable(trimmed));
      } catch (err) {
        setAvailable(null);
        setError(err.message);
      } finally {
        setChecking(false);
      }
    }, 400);

    return () => clearTimeout(timer);
  }, [needsCheck, trimmed]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!needsCheck || shownAvailable !== true) return;

    setSaving(true);
    setError("");
    try {
      const updatedUser = await updateUsername(trimmed);
      onUpdateMe(updatedUser);
      setSuccess("Username updated!");
      setAvailable(null);
    } catch (err) {
      if (err.code === "username_taken") {
        setError("This username just got taken, choose another one.");
        setAvailable(false);
      } else {
        setError(err.message || "Server error");
      }
    } finally {
      setSaving(false);
    }
  };

  if (!me) return null;

  const canSave = needsCheck && !shownChecking && shownAvailable === true && !saving;

  return (
    <div className="modal-backdrop" onClick={onClose} role="dialog" aria-modal="true">
      <div className="profile-modal" onClick={(e) => e.stopPropagation()}>
        <div className="profile-banner" />

        <button
          type="button"
          className="modal-close-btn"
          onClick={onClose}
          aria-label="Close"
        >
          ✕
        </button>

        <div className="profile-header">
          <div className="profile-avatar">
            {me.username?.[0]?.toUpperCase() || "?"}
          </div>
          <div className="profile-identity">
            <h2>{me.username}</h2>
          </div>
        </div>

        <form className="profile-form" onSubmit={handleSubmit}>
          <label htmlFor="username-input">USERNAME</label>
          <input
            id="username-input"
            type="text"
            value={username}
            onChange={(e) => {
              setUsername(e.target.value);
              setAvailable(null);
              setError("");
              setSuccess("");
            }}
            disabled={saving}
            autoComplete="off"
          />

          {shownChecking && <p className="status-msg neutral">Checking availability...</p>}
          {!shownChecking && shownAvailable === true && (
            <p className="status-msg valid">✓ Available</p>
          )}
          {!shownChecking && shownAvailable === false && (
            <p className="status-msg invalid">✕ Invalid or already used username</p>
          )}
          {error && <p className="status-msg invalid">{error}</p>}
          {success && <p className="status-msg valid">{success}</p>}

          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose}>
              Close
            </button>
            <button type="submit" className="btn-primary" disabled={!canSave}>
              {saving ? "Saving..." : "Save"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}