import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getMe } from "../services/auth/api";
import { useServers } from "../hooks/useServers";
import { initials } from "../utils/initials";
import { CreateServerModal } from "../components/CreateServerModal";
import "./Home.css";

const Home = () => {
    const navigate = useNavigate();
    const { servers, loading, error: serversError, addServer } = useServers();
    const [me, setMe] = useState(null);
    const [error, setError] = useState("");
    const [creating, setCreating] = useState(false);

    useEffect(() => {
        const loadMe = async () => {
            try {
                setMe(await getMe());
            } catch (err) {
                console.error("getMe failed:", err);
                if (err.code === "not_registered") {
                    setError("Account created, but no username registered yet");
                } else if (err.status) {
                    setError(err.message);
                } else {
                    setError("Unable to reach the server");
                }
            }
        };
        loadMe();
    }, []);

    const handleCreated = (server) => {
        addServer(server);
        setCreating(false);
        navigate(`/servers/${server.id}`);
    };

    return (
        <div className="home">
            <header className="home-header">
                <h1 className="home-title">{me ? `Bienvenue ${me.username} !` : "Bienvenue !"}</h1>
                <div className="home-actions">
                    <Link to="/join" className="home-join">Rejoindre un serveur</Link>
                    <button type="button" className="home-create" onClick={() => setCreating(true)}>
                        + Créer un serveur
                    </button>
                </div>
            </header>

            {error && <p className="home-error">{error}</p>}

            <h2 className="home-subtitle">Mes serveurs</h2>

            {loading && <p className="home-muted">Chargement…</p>}
            {!loading && serversError && <p className="home-error">{serversError}</p>}
            {!loading && !serversError && servers.length === 0 && (
                <p className="home-muted">
                    Tu n'as encore aucun serveur. Crée le tien ou rejoins-en un avec un code d'invitation.
                </p>
            )}

            <ul className="home-grid">
                {servers.map((server) => (
                    <li key={server.id}>
                        <Link to={`/servers/${server.id}`} className="home-card">
                            <span className="home-card-icon" aria-hidden="true">{initials(server.name)}</span>
                            <span className="home-card-name">{server.name}</span>
                            {server.role && <span className="home-card-role">{server.role}</span>}
                        </Link>
                    </li>
                ))}
            </ul>

            <CreateServerModal
                open={creating}
                onClose={() => setCreating(false)}
                onCreated={handleCreated}
            />
        </div>
    );
};

export default Home;