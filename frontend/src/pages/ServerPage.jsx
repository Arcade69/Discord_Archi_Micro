import { Link, useParams } from "react-router-dom";
import { useServers } from "../hooks/useServers";

// Page d'un serveur : les messages du salon choisi viendront ici.
const ServerPage = () => {
    const { serverId, channelId } = useParams();
    const { servers, loading } = useServers();

    // Serveur inconnu ou dont on n'est pas membre (mauvais lien, exclu…)
    if (!loading && !servers.some((server) => server.id === serverId)) {
        return (
            <div>
                <p>Ce serveur n'existe pas ou tu n'en fais pas partie.</p>
                <Link to="/">Retour à l'accueil</Link>
            </div>
        )
    }

    return (
        <p>
            {channelId
                ? "Les messages de ce salon arrivent bientôt."
                : "Choisis un salon dans la liste."}
        </p>
    )
}

export default ServerPage
