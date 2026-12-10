import { logout } from "../services/auth/firebase-login";
import { useNavigate} from "react-router-dom";
import { useState } from "react";


export function LogOut() {

    const navigate = useNavigate();
    const [loading, setLoading] = useState(false);

    const handleLogout = async () => {
        console.log("logout");

        setLoading(true);
        try{
            await logout();
            navigate("/login");
        } catch (err) {
            console.error(err);
        } finally {
            setLoading(false);
        }

    };
    return(
        <button type="button" className="auth-button" disabled={loading} onClick={handleLogout}>
          {loading ? "Loggin out..." : "Log Out"}
        </button>
    )
}

export default LogOut