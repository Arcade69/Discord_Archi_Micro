import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { joinServer } from "../services/api";
import { useServers } from "../hooks/useServers";
import "./JoinServer.css";

// Page « Rejoindre un serveur » : on colle le code reçu, puis on arrive dans le serveur.
// Avec un lien d'invitation (/join/<code>), le champ est déjà rempli.
const JoinServer = () => {
    const navigate = useNavigate();
    const { code: codeFromLink = "" } = useParams();
    const { reloadServers } = useServers();
    const [code, setCode] = useState(codeFromLink);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    const handleSubmit = async (event) => {
        event.preventDefault();
        const trimmed = code.trim();
        if (!trimmed) {
            setError("Colle le code d'invitation");
            return;
        }

        setError("");
        setLoading(true);
        try {
            const { server_id: serverId } = await joinServer(trimmed);
            // Le back ne renvoie que l'id : on recharge la liste pour avoir le nom du serveur
            await reloadServers();
            navigate(`/servers/${serverId}`);
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    };

    return (
        <form className="join" onSubmit={handleSubmit} noValidate>
            <h1 className="join-title">Rejoindre un serveur</h1>
            <p className="join-help">Colle le code d'invitation que tu as reçu, ou ouvre le lien d'invitation.</p>

            <label className="join-label" htmlFor="invite-code">Code d'invitation</label>
            <input
                id="invite-code"
                className="join-input"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                maxLength={64}
                autoFocus
            />
            {error && <p className="join-error">{error}</p>}

            <button type="submit" className="join-button" disabled={loading}>
                {loading ? "Connexion…" : "Rejoindre"}
            </button>
        </form>
    );
};

export default JoinServer;
