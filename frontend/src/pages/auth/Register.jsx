import { register } from "../../services/auth/firebase-login";
import { useState } from "react";
import { Link, useNavigate} from "react-router-dom";
import { getErrorMessage } from "../../utils/firebaseErrors";
import { validatePasswords, validateUsername } from "../../utils/validators";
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

        try{
            await register(email,password);
            navigate("/");
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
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