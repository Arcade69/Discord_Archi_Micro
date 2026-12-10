import { useParams } from "react-router-dom";

// Page d'un serveur : les salons et les messages viendront ici.
const ServerPage = () => {
    const { serverId } = useParams();

    return (
        <p>Serveur {serverId} : les salons arrivent bientôt.</p>
    )
}

export default ServerPage
