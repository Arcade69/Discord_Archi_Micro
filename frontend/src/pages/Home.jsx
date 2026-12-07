import { getToken } from "../services/auth/firebase-login";
import { LogOut } from "../components/LogOut"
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
            <LogOut></LogOut>
        </div>
    )
}

export default Home