import { Link } from "react-router-dom";
import "./NotFoundPage.css";

const NotFoundPage = () => {
    return (
        <div className="not-found">
            <span className="not-found-code">404</span>
            <h1>Page not found</h1>
            <p>The page you are looking for doesn't exist or has been moved.</p>
            <Link to="/" className="not-found-link">Back to main</Link>
        </div>
    );
};

export default NotFoundPage;