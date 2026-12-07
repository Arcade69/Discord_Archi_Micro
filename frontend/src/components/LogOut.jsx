import { logout } from "../services/auth/firebase-login";
import { useNavigate} from "react-router-dom";
import { useState } from "react";
import { getErrorMessage } from "../utils/firebaseErrors"


export function LogOut() {

    const navigate = useNavigate();
    const [error, setError] = useState("");
    const [info, setInfo] = useState("");
    const [loading, setLoading] = useState(false);

    const handleLogout = async(e) => {
        console.log("logout");

        setError("");
        setLoading(true);
        try{
            await logout();
            navigate("/login");
        } catch (err) {
            setError(getErrorMessage(err));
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