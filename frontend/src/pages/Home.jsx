import { getToken } from "../services/auth/firebase-login";

const Home = () => {

    const testBack = async () => {
    const token = await getToken();
    const res = await fetch("http://localhost:8000/me", {
        headers: { Authorization: `Bearer ${token}` },
    });
    console.log(res.status, await res.json());
    };

    return(
        <div>
            <button onClick={testBack}>Test back</button>
        </div>
    )
}

export default Home