import { timePretty } from "../../utils/time"
import "./Message.css"
export function Message({message}){
    return(
        <div className="message">
            <div className="user-avatar">
                {message.author_name?.[0]?.toUpperCase() || "?"}
            </div>
            <div className="message-text">
                <div className="message-header">
                    <span className="message-author"> {message.author_name}</span>
                    <span className="message-time">{timePretty(message.created_at)}</span>
                    {message.edited_at && (
                        <span className="message-edited">(edited)</span>
                    )}
                </div>
                <div className="message-content">
                    {message.content}
                </div>

            </div>

        </div>
    )
}