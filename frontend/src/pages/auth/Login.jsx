import { login, resetPassword } from "../../services/auth/firebase-login";
import { useState } from "react";
import { Link, useLocation, useNavigate} from "react-router-dom";
import { getErrorMessage } from "../../utils/firebaseErrors"; 

const Login = () => {

    const navigate = useNavigate();
    const location = useLocation();
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [error, setError] = useState("");
    const [info, setInfo] = useState("");
    const [loading, setLoading] = useState(false);

    const handleSubmit = async(e) => {
        e.preventDefault();
        setError("");
        setInfo("");
        setLoading(true);
        try{
            await login(email,password);
            // Retour à la page demandée avant la connexion, sinon l'accueil
            navigate(location.state?.from?.pathname ?? "/", { replace: true });
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setLoading(false);
        }

    };

    const handleReset = async() => {
        setError("");
        setInfo("");
        if (!email){
            return setError("Enter your email");
        }
        try {
            await resetPassword(email);
            setInfo("Reinitialisation email sent");
        } catch (err) {
            setError(errorMessages[err.code] || "Couldn't send the email" );
        }
    }

return (
    <div className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit}>
        <h1>Welcome back!</h1>
        <p className="auth-subtitle">We're so exited to see you again!</p>

        <label htmlFor="email">EMAIL</label>
        <input
          id="email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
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

        <button type="button" className="auth-link" onClick={handleReset}>
          Forgot your password ?
        </button>

        {error && <p className="auth-error">{error}</p>}
        {info && <p className="auth-info">{info}</p>}

        <button type="submit" className="auth-button" disabled={loading}>
          {loading ? "Loggin in..." : "Log In"}
        </button>

        <p className="auth-footer">
          Need an account ? <Link to="/register">Register</Link>
        </p>
      </form>
    </div>
  );
}

export default Login