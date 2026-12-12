import { useMembers } from "../../hooks/useMembers";
import { Member } from "./Member";
import "./MembersList.css";

export function MembersList({ serverId, me, status }) {
    const { members, onlineIds, loading, error } = useMembers(serverId);

    if (loading) return <p className="member-status-text">Loading...</p>;
    if (error) return <p className="member-status-text">{error}</p>;

    const isOnline = (m) =>
        onlineIds.includes(m.id) || (m.id === me?.id && status === "open");

    const online = members.filter(isOnline);
    const offline = members.filter((m) => !isOnline(m));

    return (
        <div className="member-list">
            {online.length > 0 && (
                <section className="member-section">
                    <h3 className="member-section-title">Online - {online.length}</h3>
                    {online.map((m) => (
                        <Member key={m.id} member={m} online />
                    ))}
                </section>
            )}

            {offline.length > 0 && (
                <section className="member-section">
                    <h3 className="member-section-title">Offline - {offline.length}</h3>
                    {offline.map((m) => (
                        <Member key={m.id} member={m} online={false} />
                    ))}
                </section>
            )}
        </div>
    );
}