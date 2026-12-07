import { Link } from 'react-router-dom';

const NotFoundPage = () => {
    return(
        <div className="notFound">
            <h1>404 Not Found</h1>
            <Link to='/'>Back to main</Link>
        </div>
    )
}

export default NotFoundPage