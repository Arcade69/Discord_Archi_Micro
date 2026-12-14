import { Link, useParams } from "react-router-dom";
import { useServers } from "../hooks/useServers";
import { getChannels } from "../services/api";
import { useEffect, useState } from "react";
import { DiscussionThread } from "../components/messages/DiscussionThread";
import { useOutletContext } from "react-router-dom";

// Page d'un serveur : les messages du salon choisi viendront ici.
const ServerPage = () => {
    const { serverId, channelId } = useParams();
    const { servers, loading } = useServers();
    const [channels, setChannels] = useState([]);
    const { me, subscribe, addListener, reconnectCount, sendTyping } = useOutletContext();
    
    useEffect(() => {
    let ignore = false;
    getChannels(serverId)
        .then((data) => { if (!ignore) setChannels(data); })
        .catch(() => {});
    return () => { ignore = true; };
    }, [serverId]);

    const channelName = channels.find((c) => c.id === channelId)?.name;

    // Serveur inconnu ou dont on n'est pas membre (mauvais lien, exclu…)
    if (!loading && !servers.some((server) => server.id === serverId)) {
        return (
            <div>
                <p>Ce serveur n'existe pas ou tu n'en fais pas partie.</p>
                <Link to="/">Retour à l'accueil</Link>
            </div>
        )
    }

        if (!channelId) {
        return <p>Choisis un salon dans la liste.</p>;
    }

    return <DiscussionThread key={channelId} me={me} channelId={channelId} channelName={channelName} subscribe={subscribe} addListener={addListener} reconnectCount={reconnectCount} sendTyping={sendTyping}/>;
}

export default ServerPage
