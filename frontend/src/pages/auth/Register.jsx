import { register } from "../../services/auth/firebase-login";
import { useState } from "react";
import { Link, useNavigate} from "react-router-dom";
import { getErrorMessage } from "../../utils/firebaseErrors";
import { validatePasswords, validateUsername } from "../../utils/validators";
import { isUsernameAvailable, registerUsername, rollbackFirebaseAccount } from "../../services/auth/api";
import { setRegistering } from "../../services/auth/registration";
import "./auth.css"

const Register = () => {

    const navigate = useNavigate();
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [username, setUsername] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [error, setError] = useState("");
    const [info, setInfo] = useState("");
    const [loading, setLoading] = useState(false);
    const [firebaseDone, setFirebaseDone] = useState(false);

    const handleSubmit = async(e) => {
        e.preventDefault();
        setError("");
        setInfo("");

        const validationError =
            validateUsername(username) || validatePasswords(password, confirmPassword);
        if (validationError) {
            return setError(validationError);
        }
        
        setLoading(true);
        setRegistering(true); 
        try {
            if (!firebaseDone) {
                if (!(await isUsernameAvailable(username))) {
                return setError("Username already taken, choose another one.");
                }
                await register(email, password);
                setFirebaseDone(true);
            }
            await registerUsername(username);
            setRegistering(false);
            navigate("/");
        } catch (err) {
            if (err.code === "username_taken") {
                await rollbackFirebaseAccount();
                setFirebaseDone(false);
                setError("This username just got taken, choose another one.");
            } else if (err.code === "already_registered") {
                navigate("/");
            } else {
                console.error("register failed:", err);
                setError(err.status ? err.message : getErrorMessage(err));
            }
        } finally {
            setRegistering(false);
            setLoading(false);
        }

    };


    return (
        <div className="auth-page">
        <form className="auth-card" onSubmit={handleSubmit}>
            <h1>Create an account</h1>

            <label htmlFor="email">EMAIL</label>
            <input
            id="email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            />

            <label htmlFor="username">USERNAME</label>
            <input
            id="username"
            type="text"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            />

            <label htmlFor="password">PASSWORD</label>
            <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            />

            <label htmlFor="confirmPassword">CONFIRM PASSWORD</label>
            <input
            id="confirmPassword"
            type="password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
            />

            {error && <p className="auth-error">{error}</p>}
            {info && <p className="auth-info">{info}</p>}
            {loading && <p className="auth-info">Your account is being created...</p>}

            <button type="submit" className="auth-button" disabled={loading}>
            {loading ? "Creating" : "Create account"}
            </button>

            <p className="auth-footer">
            Already an account ? <Link to="/login">Log in</Link>
            </p>
        </form>
        </div>
  );
}

export default Register