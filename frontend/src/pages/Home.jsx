import { useEffect, useState } from "react";
import { getMe } from "../services/auth/api";
import { LogOut } from "../components/LogOut";

const Home = () => {
    const [me, setMe] = useState(null);
    const [error, setError] = useState("");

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

    return (
        <div>
            {error && <p>{error}</p>}
            {!error && !me && <p>Loading...</p>}
            {me && <h1>Logged in as {me.username}</h1>}
            <LogOut />
        </div>
    );
};

export default Home;