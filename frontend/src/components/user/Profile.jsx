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

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  useEffect(() => {
    setError("");
    setSuccess("");

    const trimmed = username.trim();
    if (!trimmed || trimmed === me?.username) {
      setAvailable(null);
      setChecking(false);
      return;
    }

    setChecking(true);
    const timer = setTimeout(async () => {
      try {
        const res = await isUsernameAvailable(trimmed);
        setAvailable(res);
      } catch (err) {
        setAvailable(null);
        setError(err.message);
      } finally {
        setChecking(false);
      }
    }, 400);

    return () => clearTimeout(timer);
  }, [username, me?.username]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const trimmed = username.trim();
    if (!trimmed || trimmed === me?.username || available === false) return;

    setSaving(true);
    setError("");
    try {
      const updatedUser = await updateUsername(trimmed);
      onUpdateMe(updatedUser); 
      setSuccess("Username updated !");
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

  const isUnchanged = username.trim() === me.username;
  const canSave = !isUnchanged && !checking && available === true && !saving;

  return (
    <div className="modal-backdrop" onClick={onClose} role="dialog" aria-modal="true">
      <div className="profile-modal" onClick={(e) => e.stopPropagation()}>
        <div className="profile-banner" />

        <button
          type="button"
          className="modal-close-btn"
          onClick={onClose}
          aria-label="Fermer"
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
            onChange={(e) => setUsername(e.target.value)}
            disabled={saving}
            autoComplete="off"
          />

          {checking && <p className="status-msg neutral">Checking availability...</p>}
          {!checking && available === true && (
            <p className="status-msg valid">✓ Available</p>
          )}
          {!checking && available === false && (
            <p className="status-msg invalid">✕ Invalid or used username </p>
          )}
          {error && <p className="status-msg invalid">{error}</p>}
          {success && <p className="status-msg valid">{success}</p>}

          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose}>
              Close
            </button>
            <button type="submit" className="btn-primary" disabled={!canSave}>
              {saving ? "Enregistrement..." : "Enregistrer"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}