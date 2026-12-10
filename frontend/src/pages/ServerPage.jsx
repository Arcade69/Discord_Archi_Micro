import { useParams } from "react-router-dom";

// Page d'un serveur : les messages du salon choisi viendront ici.
const ServerPage = () => {
    const { channelId } = useParams();

    return (
        <p>
            {channelId
                ? "Les messages de ce salon arrivent bientôt."
                : "Choisis un salon dans la liste."}
        </p>
    )
}

export default ServerPage
