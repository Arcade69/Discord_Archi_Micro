import "./MembersList.css"

export function Member({member, online}) {
    return (
        <div className={online ? "member" : "member member-offline"}>            <div className="member-avatar-wrap">
            <div className="user-avatar">
                {member.username?.[0]?.toUpperCase() || "?"}
            </div>
            <span
                className={online ? "member-status member-status-online" : "member-status"}
                role="img"
                aria-label={online ? "Online" : "Offline"}
            />
            </div>
            <div className="member-username">
                <span>{member.username}</span>
            </div>

        </div>
    );
};